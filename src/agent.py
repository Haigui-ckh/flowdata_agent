import json
from typing import TypedDict, Literal
from langgraph.graph import StateGraph, END
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage, AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableConfig

from src.state import AgentState
from src.config import get_llm
from src.serializer import serialize_graph
from src.tools import add_processing_node, update_node_config, delete_node, run_layout

# --- 1. Analyzer Node ---
def analyzer_node(state: AgentState):
    """
    The brain of the agent.
    1. Updates semantic view.
    2. Sends context + query to LLM.
    3. Decides which tool to call.
    """
    # 1. Update Semantic View
    # In a real app, this might be optimized to not run every time if no change happened
    # serialize_graph(state) depends on raw_nodes/raw_edges which are Dicts (JSON serializable)
    state["semantic_view"] = serialize_graph(state)
    
    # 2. Prepare Prompt
    system_prompt = f"""You are a React Flow Intelligent Orchestration Agent.
Your goal is to modify the workflow based on the user's request.

Current Workflow (Semantic View):
```json
{state["semantic_view"]}
```

Available Tools:
- add_processing_node: Add a new node (e.g., LLM, process, output) after a specific node.
- update_node_config: Update a configuration value of a specific node.
- delete_node: Delete a node and its connections.

Rules:
1. Analyze the user query carefully.
2. Call the appropriate tools to modify the graph.
3. If the user request is ambiguous, make a reasonable assumption.
4. Return a tool call if action is needed.
5. If the task is completed, return a final text response describing what you did.
"""
    
    # Construct message history: System Prompt + Conversation History
    # state["messages"] contains the running log of Human/AI/Tool messages.
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    
    # 3. Call LLM with Tools
    llm = get_llm()
    # Bind tools to LLM
    llm_with_tools = llm.bind_tools([add_processing_node, update_node_config, delete_node])
    
    # Convert messages to list of dicts to ensure JSON serializability
    # This is a robust fallback if BaseMessage objects cause issues with specific clients
    sanitized_messages = []
    for msg in messages:
        # Handle dict messages (already sanitized or passed directly)
        if isinstance(msg, dict):
            sanitized_messages.append(msg)
            continue
            
        if isinstance(msg, SystemMessage):
            sanitized_messages.append({"role": "system", "content": msg.content})
        elif isinstance(msg, HumanMessage):
            sanitized_messages.append({"role": "user", "content": msg.content})
        elif isinstance(msg, ToolMessage):
             sanitized_messages.append({
                 "role": "tool", 
                 "tool_call_id": msg.tool_call_id, 
                 "content": msg.content
             })
        elif isinstance(msg, AIMessage):
            # Explicitly handle AIMessage
            msg_dict = {"role": "assistant", "content": msg.content or ""}
            if msg.tool_calls:
                # Convert LangChain tool_calls to OpenAI format
                openai_tool_calls = []
                for tc in msg.tool_calls:
                    openai_tool_calls.append({
                        "id": tc["id"],
                        "type": "function",
                        "function": {
                            "name": tc["name"],
                            "arguments": json.dumps(tc["args"])
                        }
                    })
                msg_dict["tool_calls"] = openai_tool_calls
            sanitized_messages.append(msg_dict)
        elif hasattr(msg, "tool_calls") and msg.tool_calls:
             # Fallback for other message types that might have tool calls
             # Same conversion needed
             openai_tool_calls = []
             for tc in msg.tool_calls:
                openai_tool_calls.append({
                    "id": tc["id"],
                    "type": "function",
                    "function": {
                        "name": tc["name"],
                        "arguments": json.dumps(tc["args"])
                    }
                })
             sanitized_messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": openai_tool_calls
            })
        else:
            # Fallback for generic messages
            # If it's a BaseMessage but not one of the above, treat as assistant or user?
            # Safest is to try to extract content.
            role = "user" if isinstance(msg, HumanMessage) else "assistant"
            sanitized_messages.append({"role": role, "content": getattr(msg, "content", str(msg))})
            
    try:
        response = llm_with_tools.invoke(sanitized_messages)
    except Exception as e:
        # Fallback debug: sometimes client kwargs cause issues if not clean
        import traceback
        traceback.print_exc()
        print(f"LLM Invoke Error: {e}")
        raise e
    
    # Convert AIMessage response to dict to avoid serialization issues in LangGraph state
    response_dict = {
        "role": "assistant",
        "content": response.content or ""
    }
    if response.tool_calls:
        # Actually, let's keep it simple: Convert to dict that mimics the structure needed.
        # LangChain's tool_calls are typically [{'name':..., 'args':..., 'id':...}]
        response_dict["tool_calls"] = response.tool_calls
        
    # If it's a dict, we need to ensure Executor can read it.
    # Executor: last_message.tool_calls
    # If last_message is a dict, we need last_message["tool_calls"]
    
    return {"messages": [response_dict]}

# --- 2. Executor Node (Tool Runner) ---
def executor_node(state: AgentState):
    """
    Executes the tool calls generated by the Analyzer.
    """
    last_message = state["messages"][-1]
    
    if isinstance(last_message, dict):
        tool_calls = last_message.get("tool_calls", [])
    else:
        tool_calls = getattr(last_message, "tool_calls", [])
    
    results = []
    for tool_call in tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call["args"]
        tool_id = tool_call["id"]
        
        # Inject state into tool args for execution ONLY
        # Must copy to avoid modifying the message history (which would cause circular ref)
        execution_args = tool_args.copy()
        execution_args["state"] = state
        
        if tool_name == "add_processing_node":
            output = add_processing_node.func(**execution_args)
        elif tool_name == "update_node_config":
            output = update_node_config.func(**execution_args)
        elif tool_name == "delete_node":
            output = delete_node.func(**execution_args)
        else:
            output = f"Error: Unknown tool {tool_name}"
            
        # Return dict representation of ToolMessage
        results.append({
            "role": "tool",
            "tool_call_id": tool_id,
            "content": str(output)
        })
        
    return {"messages": results}

# --- 3. Layout Manager Node ---
def layout_manager_node(state: AgentState):
    """
    Checks if layout is needed and runs the engine.
    """
    if state.get("layout_needed", False):
        state = run_layout(state)
        # Add a system message indicating layout was updated? Optional.
    return state

# --- 4. Conditional Logic ---
def should_continue(state: AgentState) -> Literal["executor", "layout_manager"]:
    messages = state["messages"]
    last_message = messages[-1]
    
    if isinstance(last_message, dict):
        has_tool_calls = bool(last_message.get("tool_calls"))
    else:
        has_tool_calls = hasattr(last_message, "tool_calls") and bool(last_message.tool_calls)
    
    # If LLM made tool calls, go to executor
    if has_tool_calls:
        return "executor"
    
    # Otherwise, go to layout manager (then end)
    return "layout_manager"

def after_execution(state: AgentState) -> Literal["analyzer"]:
    # After executing tools, loop back to analyzer to see if more steps are needed
    # Or we could stop. For a simple command, we might want to stop or let LLM confirm.
    # Standard ReAct loops back.
    # To prevent infinite loops, we should check if the last tool output indicates completion
    # or just let the LLM decide to stop (return text instead of tool call).
    return "analyzer"

# --- 5. Graph Definition ---
def build_agent():
    workflow = StateGraph(AgentState)
    
    workflow.add_node("analyzer", analyzer_node)
    workflow.add_node("executor", executor_node)
    workflow.add_node("layout_manager", layout_manager_node)
    
    workflow.set_entry_point("analyzer")
    
    workflow.add_conditional_edges(
        "analyzer",
        should_continue,
        {
            "executor": "executor",
            "layout_manager": "layout_manager"
        }
    )
    
    workflow.add_edge("executor", "analyzer") # Loop back to allow multi-step
    workflow.add_edge("layout_manager", END)
    
    return workflow.compile()

# Singleton accessor
agent_app = build_agent()
