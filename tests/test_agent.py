import pytest
import sys
import os
from unittest.mock import MagicMock, patch
from langchain_core.messages import AIMessage, SystemMessage

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agent import agent_app
from src.state import AgentState

def test_agent_simple_flow():
    """
    Test a full conversation flow: User asks to add a node.
    We use Mock LLMs to simulate the ReAct architecture (Planner -> Action Mapper -> Executor).
    """
    # 1. Setup initial state
    initial_state: AgentState = {
        "raw_nodes": [{"id": "start", "type": "input", "data": {"label": "Start"}, "position": {"x": 0, "y": 0}}],
        "raw_edges": [],
        "messages": [{"role": "user", "content": "Add a LLM node with model gpt-4 after the start node."}],
        "user_query": "Add a LLM node with model gpt-4 after the start node.",
        "layout_needed": False,
        "semantic_view": "",
        "sidecar_registry": {},
        "plan": [],
        "current_step": "",
        "reflection": "",
        "error_count": 0,
        "history_snapshot": ""
    }
    
    print("Graph compiled successfully.")
    assert agent_app is not None

    # 2. Prepare Mock LLM for Planner
    mock_planner_llm = MagicMock()
    mock_structured_llm = MagicMock()
    mock_planner_llm.with_structured_output.return_value = mock_structured_llm
    
    # Define simulated Planner outputs
    # Cycle 1: Plan to add node
    class MockPlannerOutput1:
        thought = "I need to add an LLM node after start."
        plan = ["1. Add LLM node"]
        current_step = "1. Add LLM node"
    
    # Cycle 2: Done
    class MockPlannerOutput2:
        thought = "The node was added successfully."
        plan = ["1. Add LLM node"]
        current_step = "DONE"
        
    mock_structured_llm.invoke.side_effect = [MockPlannerOutput1(), MockPlannerOutput2()]

    # 3. Prepare Mock LLM for Action Mapper
    mock_action_llm = MagicMock()
    mock_bound_action_llm = MagicMock()
    mock_action_llm.bind_tools.return_value = mock_bound_action_llm
    
    mock_action_response = AIMessage(
        content="",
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
    mock_bound_action_llm.invoke.return_value = mock_action_response

    # Route get_llm based on context to simulate different LLM roles
    def mock_get_llm_side_effect():
        # A simple hack: return a magic mock that has both with_structured_output and bind_tools
        # and route their returns to our pre-defined mocks.
        combo_mock = MagicMock()
        combo_mock.with_structured_output.return_value = mock_structured_llm
        combo_mock.bind_tools.return_value = mock_bound_action_llm
        return combo_mock

    # 4. Run the Agent with Mock
    with patch("src.agent.get_llm", side_effect=mock_get_llm_side_effect):
        print("--- Invoking Agent with Initial State ---")
        final_state = agent_app.invoke(initial_state)
        print("--- Agent Execution Finished ---")

    # 5. Verify Results
    assert len(final_state["raw_nodes"]) == 2
    new_node = final_state["raw_nodes"][1]
    assert new_node["type"] == "llm"
    assert new_node["data"]["model"] == "gpt-4"
    assert len(final_state["raw_edges"]) == 1
    assert final_state["layout_needed"] is False
    
    print("Verification Passed: Node added and layout handled via ReAct.")

if __name__ == "__main__":
    test_agent_simple_flow()
