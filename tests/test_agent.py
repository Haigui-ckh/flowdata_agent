import pytest
import sys
import os
from unittest.mock import MagicMock, patch
from langchain_core.messages import AIMessage

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agent import agent_app
from langchain_core.messages import HumanMessage
from src.state import AgentState

def test_agent_simple_flow():
    """
    Test a full conversation flow: User asks to add a node.
    We use a Mock LLM to simulate the decision-making process, ensuring the test 
    runs deterministically without requiring a real API key.
    """
    # 1. Setup initial state
    initial_state: AgentState = {
        "raw_nodes": [{"id": "start", "type": "input", "data": {"label": "Start"}, "position": {"x": 0, "y": 0}}],
        "raw_edges": [],
        "messages": [{"role": "user", "content": "Add a LLM node with model gpt-4 after the start node."}],
        "user_query": "Add a LLM node with model gpt-4 after the start node.",
        "layout_needed": False,
        "semantic_view": ""
    }
    
    print("Graph compiled successfully.")
    assert agent_app is not None

    # 2. Prepare Mock LLM
    # We need to mock: get_llm() -> llm object -> bind_tools() -> bound_llm -> invoke() -> AIMessage
    mock_llm = MagicMock()
    mock_bound_llm = MagicMock()
    mock_llm.bind_tools.return_value = mock_bound_llm
    
    # Define the simulated responses from the LLM
    # Response 1: Call the tool
    mock_response_1 = AIMessage(
        content="I will add the node as requested.",
        tool_calls=[{
            "name": "add_processing_node",
            "args": {
                "node_type": "llm", 
                "prev_node_id": "start", 
                "config": '{"model": "gpt-4"}'
            },
            "id": "call_mock_123"
        }]
    )
    
    # Response 2: Stop (No tool calls)
    mock_response_2 = AIMessage(content="Done.")
    
    # Set side_effect to return different responses in sequence
    mock_bound_llm.invoke.side_effect = [mock_response_1, mock_response_2]

    # 3. Run the Agent with Mock
    # We patch 'src.agent.get_llm' to return our mock_llm
    with patch("src.agent.get_llm", return_value=mock_llm):
        print("--- Invoking Agent with Initial State ---")
        
        # >>> INJECTION HAPPENS HERE <<<
        final_state = agent_app.invoke(initial_state)
        
        print("--- Agent Execution Finished ---")

    # 4. Verify Results
    # The agent should have:
    #   1. Analyzed (Mock LLM called)
    #   2. Executed (Tool added the node)
    #   3. Managed Layout (Since tool set layout_needed=True)
    
    # Check if new node exists
    assert len(final_state["raw_nodes"]) == 2
    new_node = final_state["raw_nodes"][1]
    assert new_node["type"] == "llm"
    assert new_node["data"]["model"] == "gpt-4"
    
    # Check if edge exists
    assert len(final_state["raw_edges"]) == 1
    
    # Check if layout was reset (Layout Manager should have run)
    assert final_state["layout_needed"] is False
    
    print("Verification Passed: Node added and layout handled.")

if __name__ == "__main__":
    test_agent_simple_flow()
