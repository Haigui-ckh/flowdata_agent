import sys
import os
import json

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.state import AgentState
from src.tools import add_processing_node, update_node_config, delete_node, run_layout

def test_add_processing_node():
    # Setup State
    state: AgentState = {
        "raw_nodes": [{"id": "start", "type": "input", "data": {}, "position": {"x": 0, "y": 0}}],
        "raw_edges": [],
        "messages": [],
        "user_query": "",
        "layout_needed": False,
        "semantic_view": ""
    }
    
    # Action
    config_data = json.dumps({"model": "gpt-4"})
    # Manually calling the function to bypass Pydantic validation issues during testing if necessary
    # But let's try invoking correctly first.
    # The issue might be that invoke() maps args by name, and maybe there's a conflict or order issue.
    # Let's try direct function call for unit testing logic if invoke keeps failing on argument binding.
    # result = add_processing_node.invoke(
    #     {"node_type": "llm", "prev_node_id": "start", "config": config_data, "state": state}
    # )
    # Direct call to bypass Tool wrapper overhead for unit logic test
    result = add_processing_node.func(node_type="llm", prev_node_id="start", config=config_data, state=state)
    
    # Assertions
    assert len(state["raw_nodes"]) == 2
    new_node = state["raw_nodes"][1]
    assert new_node["type"] == "llm"
    assert new_node["data"]["model"] == "gpt-4"
    
    assert len(state["raw_edges"]) == 1
    edge = state["raw_edges"][0]
    assert edge["source"] == "start"
    assert edge["target"] == new_node["id"]
    
    assert state["layout_needed"] is True
    print("test_add_processing_node passed")

def test_update_node_config():
    # Setup State
    state: AgentState = {
        "raw_nodes": [{"id": "n1", "type": "llm", "data": {"temp": 0.5}, "position": {"x": 0, "y": 0}}],
        "raw_edges": [],
        "messages": [],
        "user_query": "",
        "layout_needed": False,
        "semantic_view": ""
    }
    
    # Action
    # result = update_node_config.invoke(
    #     {"node_id": "n1", "config_key": "temp", "config_value": 0.7, "state": state}
    # )
    result = update_node_config.func(node_id="n1", config_key="temp", config_value=0.7, state=state)
    
    # Assertions
    node = state["raw_nodes"][0]
    assert node["data"]["temp"] == 0.7
    assert state["layout_needed"] is False
    print("test_update_node_config passed")

def test_delete_node():
    # Setup State
    state: AgentState = {
        "raw_nodes": [
            {"id": "n1", "type": "start", "data": {}, "position": {"x": 0, "y": 0}},
            {"id": "n2", "type": "end", "data": {}, "position": {"x": 100, "y": 0}}
        ],
        "raw_edges": [{"source": "n1", "target": "n2"}],
        "messages": [],
        "user_query": "",
        "layout_needed": False,
        "semantic_view": ""
    }
    
    # Action
    # result = delete_node.invoke({"node_id": "n2", "state": state})
    result = delete_node.func(node_id="n2", state=state)
    
    # Assertions
    assert len(state["raw_nodes"]) == 1
    assert state["raw_nodes"][0]["id"] == "n1"
    assert len(state["raw_edges"]) == 0
    assert state["layout_needed"] is True
    print("test_delete_node passed")

def test_run_layout():
    # Setup State
    state: AgentState = {
        "raw_nodes": [
            {"id": "n1", "position": {"x": 0, "y": 0}},
            {"id": "n2", "position": {"x": 0, "y": 0}}
        ],
        "raw_edges": [],
        "messages": [],
        "user_query": "",
        "layout_needed": True,
        "semantic_view": ""
    }
    
    # Action
    new_state = run_layout(state)
    
    # Assertions
    assert new_state["layout_needed"] is False
    assert new_state["raw_nodes"][0]["position"]["x"] == 0
    assert new_state["raw_nodes"][1]["position"]["x"] == 200 # Spacing applied
    print("test_run_layout passed")

if __name__ == "__main__":
    test_add_processing_node()
    test_update_node_config()
    test_delete_node()
    test_run_layout()
