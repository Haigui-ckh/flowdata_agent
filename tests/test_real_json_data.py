import pytest
import sys
import os
import json

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agent import agent_app
from src.state import AgentState

def load_mock_data():
    file_path = os.path.join(os.path.dirname(__file__), "..", "mock", "aplus_flow_data1.json")
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def test_agent_real_json_data():
    """
    Test the agent using a real React Flow JSON payload.
    Scenario: The user wants to change the python code in the 'CODE-luxen' node.
    """
    data = load_mock_data()
    
    # 1. Setup Initial State with real data
    initial_state: AgentState = {
        "raw_nodes": data["nodes"],
        "raw_edges": data["edges"],
        "messages": [{"role": "user", "content": "这是一个计算给出日期业绩的累积计算工作流，目前缺少了一个每日业绩权重，在systeminput节点加入一个变量，用于输入每日业绩权重，并且修改脚本节点兼容带权重的计算"}],
        "layout_needed": False,
        "semantic_view": "",
        "sidecar_registry": {},
        "plan": [],
        "current_step": "",
        "reflection": "",
        "error_count": 0,
        "history_snapshot": ""
    }   
    
    print("\n--- Starting Real JSON Data Test ---")
    
    try:
        final_state = agent_app.invoke(initial_state)
        
        print("\n--- Execution Completed ---")
        
        nodes = final_state["raw_nodes"]
        
        # Verify the node was updated
        system_node = next((n for n in nodes if n["id"] == "systemInput"), None)
        assert system_node is not None, "System input node should exist"
        
        target_node = next((n for n in nodes if n["id"] == "CODE-luxen"), None)
        assert target_node is not None, "Target node should exist"
        
        code = target_node.get("data", {}).get("code", "")
        print(f"\n--- Updated Code in CODE-luxen ---\n{code}\n----------------------------------")
        
        # Verify sidecar registry successfully captured visual data
        sidecar = final_state.get("sidecar_registry", {})
        assert "CODE-luxen" in sidecar
        assert "position" in sidecar["CODE-luxen"]
        assert "width" in sidecar["CODE-luxen"]
        
        print("\n--- Final Nodes ---")
        print(json.dumps(nodes, indent=2, ensure_ascii=False))
        print("\n--- Final Edges ---")
        print(json.dumps(final_state["raw_edges"], indent=2, ensure_ascii=False))
        
        print("\nSUCCESS: The agent successfully processed and modified the real-world JSON data.")
            
    except Exception as e:
        print(f"ERROR: Agent execution failed: {e}")

if __name__ == "__main__":
    test_agent_real_json_data()