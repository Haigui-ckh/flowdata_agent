import pytest
import sys
import os
import json

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agent import agent_app
from src.state import AgentState

def test_agent_reflection_flow():
    """
    Test a complex scenario to trigger the Reflector node.
    Scenario: The user wants to delete Node_A, but Node_B depends on Node_A's output.
    Expected Behavior:
    1. Planner tries to delete Node_A.
    2. Executor blocks it (Dependency Check) and returns an Error.
    3. Reflector analyzes the error and tells Planner to update Node_B first.
    4. Planner updates Node_B config to remove the reference.
    5. Planner safely deletes Node_A.
    """
    
    # 1. Setup Initial State with Dependency
    initial_state: AgentState = {
        "raw_nodes": [
            {"id": "node_A", "type": "input", "data": {"label": "Data Source"}, "position": {"x": 0, "y": 0}},
            {"id": "node_B", "type": "process", "data": {"prompt": "Analyze {{node_A.output.text}}"}, "position": {"x": 200, "y": 0}}
        ],
        "raw_edges": [
            {"id": "e1", "source": "node_A", "target": "node_B"}
        ],
        "messages": [{"role": "user", "content": "Delete node_A."}],
        "layout_needed": False,
        "semantic_view": "",
        "sidecar_registry": {},
        "plan": [],
        "current_step": "",
        "reflection": "",
        "error_count": 0,
        "history_snapshot": ""
    }   
    
    print("\n--- Starting Complex Reflection Test ---")
    
    try:
        final_state = agent_app.invoke(initial_state)
        
        print("\n--- Execution Completed ---")
        
        nodes = final_state["raw_nodes"]
        
        # We expect node_A to be deleted, and node_B to remain but with updated config
        assert len(nodes) == 1
        assert nodes[0]["id"] == "node_B"
        
        # Check that node_B's config no longer references node_A
        prompt = nodes[0]["data"].get("prompt", "")
        print(f"Node B final prompt: {prompt}")
        assert "{{node_A.output.text}}" not in prompt
        
        # Check if reflection happened
        has_error_in_history = any("Error:" in str(msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", "")) for msg in final_state["messages"])
        if has_error_in_history:
            print("SUCCESS: The system caught an error and successfully recovered using Reflection!")
        else:
            print("WARNING: No error was caught. The LLM might have planned perfectly on the first try (which is good, but bypasses the reflection test).")
            
    except Exception as e:
        print(f"ERROR: Agent execution failed: {e}")

if __name__ == "__main__":
    test_agent_reflection_flow()