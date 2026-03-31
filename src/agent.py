import json
import re
from typing import TypedDict, Literal, List
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, END
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from src.state import AgentState
from src.config import get_llm, build_planner_prompt, build_action_mapper_prompt, build_reflector_prompt
from src.serializer import serialize_graph
from src.tools import add_processing_node, update_node_config, delete_node, connect_nodes, disconnect_nodes, insert_and_rewire_node, run_layout
from src.logger import agent_logger

# --- Pydantic Models for Structured Output ---
class PlannerOutput(BaseModel):
    thought: str = Field(description="Analyze the user query, current graph state, and any previous reflections. Think step-by-step about what needs to be done.")
    plan: List[str] = Field(description="A list of macro steps to accomplish the user's goal. e.g. ['Update node_A config to remove reference', 'Delete node_B']")
    current_step: str = Field(description="The single, specific next step from the plan to execute right now. Set to 'DONE' if the plan is completely finished.")

class ReflectionOutput(BaseModel):
    analysis: str = Field(description="Analyze why the tool execution failed based on the error message.")
    correction_advice: str = Field(description="Provide specific advice to the Planner on how to adjust the plan or parameters to fix this error.")
    needs_rollback: bool = Field(description="Set to true ONLY if the graph is in an unrecoverable bad state and we must revert to the previous snapshot.")

def clean_and_parse_json(content: str) -> dict:
    """
    Attempts to clean and parse a JSON string that might have formatting issues,
    such as unescaped newlines or trailing commas.
    """
    content = content.strip()
    if content.startswith("```json"):
        content = content[7:]
    if content.startswith("```"):
        content = content[3:]
    if content.endswith("```"):
        content = content[:-3]
        
    content = content.strip()
    
    try:
        return json.loads(content)
    except json.JSONDecodeError as e:
        agent_logger.warning(f"Initial JSON parse failed: {e}. Attempting to clean...")
        
        # Heuristic 1: Escape newlines inside strings
        # This regex looks for newlines that are NOT followed by a quote or bracket
        # It's a crude way to find newlines inside string values
        cleaned_content = ""
        in_string = False
        for char in content:
            if char == '"' and (not cleaned_content or cleaned_content[-1] != '\\'):
                in_string = not in_string
            if char == '\n' and in_string:
                cleaned_content += '\\n'
            else:
                cleaned_content += char
                
        try:
            parsed = json.loads(cleaned_content)
            agent_logger.info("Successfully parsed using manual newline escaping.")
            return parsed
        except json.JSONDecodeError:
            pass
        
        # Let's try a fallback using ast.literal_eval if it looks like a python dict string
        import ast
        try:
            # Replace true/false/null with Python equivalents
            py_str = content.replace('true', 'True').replace('false', 'False').replace('null', 'None')
            # For multiline code strings, ast.literal_eval might fail if they are not triple-quoted.
            # We can try a more aggressive regex to extract just the JSON part if there is surrounding text
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                py_str = json_match.group(0).replace('true', 'True').replace('false', 'False').replace('null', 'None')
                parsed = ast.literal_eval(py_str)
                if isinstance(parsed, dict):
                    agent_logger.info("Successfully parsed using ast.literal_eval fallback.")
                    return parsed
        except Exception as ast_e:
            agent_logger.warning(f"ast fallback failed: {ast_e}")
            
        raise e

# --- 1. Planner Node ---
def planner_node(state: AgentState):
    """
    The reasoning brain. Analyzes the graph, user query, and reflections to formulate a plan.
    """
    agent_logger.info("=== Entering Planner Node ===")
    state["semantic_view"] = serialize_graph(state)
    
    # Save snapshot before making any plans/changes (if not already saved in this cycle)
    if not state.get("history_snapshot"):
        state["history_snapshot"] = json.dumps({
            "raw_nodes": state["raw_nodes"],
            "raw_edges": state["raw_edges"]
        })
        agent_logger.debug("Saved state snapshot.")
    
    llm = get_llm()
    planner_prompt = build_planner_prompt(state["semantic_view"])
    
    messages = [SystemMessage(content=planner_prompt)] + state["messages"]
    
    if state.get("reflection"):
        agent_logger.info(f"Applying Reflection to Planner: {state['reflection']}")
        messages.append(SystemMessage(content=f"Previous Execution Failed. Reflection:\n{state['reflection']}\nPlease adjust your plan accordingly."))
        
    try:
        response = llm.invoke(messages)
        content = response.content
        agent_logger.debug(f"Planner Raw Output:\n{content}")
        
        parsed_json = clean_and_parse_json(content)
        planner_result = PlannerOutput(**parsed_json)
        
        agent_logger.info(f"Planner Thought: {planner_result.thought}")
        agent_logger.info(f"Planner Plan: {planner_result.plan}")
        agent_logger.info(f"Planner Next Step: {planner_result.current_step}")
    except Exception as e:
        agent_logger.error(f"Planner Error: {e}")
        # Final fallback: Ask Reflector to fix it? No, just force a reflection by returning a dummy step that will fail
        planner_result = PlannerOutput(
            thought=f"Error parsing JSON output: {e}. I will try to generate a simpler plan.",
            plan=["Recover from JSON parsing error"],
            current_step="DONE" # Fallback to DONE to prevent infinite loops of bad JSON
        )
        
    # Prevent infinite loops
    if len(state["messages"]) > 20:
        agent_logger.warning("Max iterations reached. Forcing DONE.")
        planner_result.current_step = "DONE"
        
    # Update state with plan
    return {
        "plan": planner_result.plan,
        "current_step": planner_result.current_step,
        "messages": [AIMessage(content=f"Thought: {planner_result.thought}\nPlan: {planner_result.plan}\nNext Step: {planner_result.current_step}")]
    }

# --- 2. Action Mapper Node ---
def action_mapper_node(state: AgentState):
    """
    Translates the `current_step` into a specific tool call.
    """
    agent_logger.info("=== Entering Action Mapper Node ===")
    if state["current_step"] == "DONE":
        agent_logger.info("Current step is DONE. Skipping action mapping.")
        return state
        
    system_prompt = build_action_mapper_prompt(state["semantic_view"], state["current_step"])
    
    messages = [SystemMessage(content=system_prompt), HumanMessage(content="Please generate the tool call for the current step.")]
    
    llm = get_llm()
    llm_with_tools = llm.bind_tools([add_processing_node, insert_and_rewire_node, update_node_config, delete_node, connect_nodes, disconnect_nodes])
    
    response = llm_with_tools.invoke(messages)
    
    response_dict = {
        "role": "assistant",
        "content": response.content or ""
    }
    if response.tool_calls:
        agent_logger.info(f"Action Mapper generated Tool Calls: {[tc['name'] for tc in response.tool_calls]}")
        agent_logger.debug(f"Tool Call Arguments: {response.tool_calls}")
        response_dict["tool_calls"] = response.tool_calls
    else:
        agent_logger.warning("Action Mapper did not generate any Tool Calls.")
        
    return {"messages": [response_dict]}

# --- 3. Executor Node ---
def executor_node(state: AgentState):
    """
    Executes the tool call generated by the Action Mapper.
    Catches errors and routes to Reflector if needed.
    """
    agent_logger.info("=== Entering Executor Node ===")
    last_message = state["messages"][-1]
    
    if isinstance(last_message, dict):
        tool_calls = last_message.get("tool_calls", [])
    else:
        tool_calls = getattr(last_message, "tool_calls", [])
    
    if not tool_calls:
        agent_logger.error("No tool call generated by Action Mapper.")
        # Ensure we return a properly formatted AI message with tool_calls for LangChain/OpenAI compatibility
        # If no tool was generated, we must simulate a failure tool call or a direct text response.
        # Returning a raw tool message without a preceding AI tool call message breaks API rules.
        return {"messages": [AIMessage(content="Error: Action Mapper failed to generate a valid tool call. I need to retry or adjust my plan.")]}

    # We expect only one tool call per step in this architecture
    tool_call = tool_calls[0]
    tool_name = tool_call["name"]
    tool_args = tool_call["args"]
    tool_id = tool_call["id"]
    
    agent_logger.info(f"Executing Tool: {tool_name}")
    agent_logger.debug(f"Tool Args: {tool_args}")
    
    execution_args = tool_args.copy()
    execution_args["state"] = state
    
    try:
        if tool_name == "add_processing_node":
            output = add_processing_node.func(**execution_args)
        elif tool_name == "insert_and_rewire_node":
            output = insert_and_rewire_node.func(**execution_args)
        elif tool_name == "update_node_config":
            output = update_node_config.func(**execution_args)
        elif tool_name == "delete_node":
            output = delete_node.func(**execution_args)
        elif tool_name == "connect_nodes":
            output = connect_nodes.func(**execution_args)
        elif tool_name == "disconnect_nodes":
            output = disconnect_nodes.func(**execution_args)
        else:
            output = f"Error: Unknown tool {tool_name}"
    except Exception as e:
        output = f"Error: Tool execution raised an exception: {str(e)}"
        
    is_error = "Error:" in str(output)
    
    if is_error:
        agent_logger.error(f"Tool Execution Failed: {output}")
    else:
        agent_logger.info(f"Tool Execution Success: {output}")
    
    return {
        "messages": [{
            "role": "tool",
            "tool_call_id": tool_id,
            "content": str(output)
        }],
        "raw_nodes": state["raw_nodes"],
        "raw_edges": state["raw_edges"],
        "layout_needed": state["layout_needed"],
        "error_count": state.get("error_count", 0) + 1 if is_error else 0
    }

# --- 4. Reflector Node ---
def reflector_node(state: AgentState):
    """
    Analyzes tool errors and provides correction advice. Triggers rollback if needed.
    """
    agent_logger.info("=== Entering Reflector Node ===")
    last_tool_msg = state["messages"][-1]
    error_content = last_tool_msg.get("content", "") if isinstance(last_tool_msg, dict) else getattr(last_tool_msg, "content", "")
    
    agent_logger.warning(f"Reflector analyzing error: {error_content}")
    
    system_prompt = build_reflector_prompt(error_content, state.get("plan"), state.get("current_step"))

    llm = get_llm()
    
    try:
        response = llm.invoke([SystemMessage(content=system_prompt)])
        content = response.content
        agent_logger.debug(f"Reflector Raw Output:\n{content}")
        
        parsed_json = clean_and_parse_json(content)
        reflection = ReflectionOutput(**parsed_json)
        
        agent_logger.info(f"Reflection Analysis: {reflection.analysis}")
        agent_logger.info(f"Reflection Advice: {reflection.correction_advice}")
        agent_logger.info(f"Needs Rollback: {reflection.needs_rollback}")
    except Exception as e:
        agent_logger.error(f"Reflector Error: {e}")
        reflection = ReflectionOutput(
            analysis="Failed to parse reflection.",
            correction_advice="Please review the last error and adjust the plan.",
            needs_rollback=False
        )
        
    update_dict = {
        "reflection": f"Analysis: {reflection.analysis}\nAdvice: {reflection.correction_advice}"
    }
    
    # Rollback logic
    if reflection.needs_rollback or state.get("error_count", 0) >= 3:
        agent_logger.warning(f"Triggering Rollback! Error count: {state.get('error_count', 0)}, Needs rollback: {reflection.needs_rollback}")
        if state.get("history_snapshot"):
            snapshot = json.loads(state["history_snapshot"])
            update_dict["raw_nodes"] = snapshot["raw_nodes"]
            update_dict["raw_edges"] = snapshot["raw_edges"]
            update_dict["reflection"] += "\n[SYSTEM: State has been rolled back to previous snapshot due to unrecoverable errors.]"
            update_dict["error_count"] = 0
            agent_logger.info("Rollback applied successfully.")
        else:
            agent_logger.error("Failed to rollback: No history snapshot available.")
            
    return update_dict

# --- 5. Layout Manager Node ---
def layout_manager_node(state: AgentState):
    """
    Checks if layout is needed and runs the engine.
    """
    agent_logger.info("=== Entering Layout Manager Node ===")
    if state.get("layout_needed", False):
        agent_logger.info("Layout needed. Running layout engine...")
        state = run_layout(state)
        agent_logger.info("Layout engine completed.")
    else:
        agent_logger.info("Layout not needed. Skipping.")
    return state

# --- 6. Conditional Logic ---
def route_from_planner(state: AgentState) -> Literal["action_mapper", "layout_manager"]:
    if state.get("current_step") == "DONE":
        agent_logger.info("Routing from Planner -> Layout Manager (DONE)")
        return "layout_manager"
    agent_logger.info("Routing from Planner -> Action Mapper")
    return "action_mapper"

def route_from_executor(state: AgentState) -> Literal["reflector", "planner"]:
    last_msg = state["messages"][-1]
    content = last_msg.get("content", "") if isinstance(last_msg, dict) else getattr(last_msg, "content", "")
    
    if "Error:" in content:
        agent_logger.info("Routing from Executor -> Reflector (Error detected)")
        return "reflector"
    agent_logger.info("Routing from Executor -> Planner (Success)")
    return "planner"

# --- 7. Graph Definition ---
def build_agent():
    workflow = StateGraph(AgentState)
    
    workflow.add_node("planner", planner_node)
    workflow.add_node("action_mapper", action_mapper_node)
    workflow.add_node("executor", executor_node)
    workflow.add_node("reflector", reflector_node)
    workflow.add_node("layout_manager", layout_manager_node)
    
    workflow.set_entry_point("planner")
    
    workflow.add_conditional_edges(
        "planner",
        route_from_planner,
        {
            "action_mapper": "action_mapper",
            "layout_manager": "layout_manager"
        }
    )
    
    workflow.add_edge("action_mapper", "executor")
    
    workflow.add_conditional_edges(
        "executor",
        route_from_executor,
        {
            "reflector": "reflector",
            "planner": "planner"
        }
    )
    
    workflow.add_edge("reflector", "planner")
    workflow.add_edge("layout_manager", END)
    
    return workflow.compile()

# Singleton accessor
agent_app = build_agent()
