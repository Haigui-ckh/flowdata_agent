import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.state import AgentState
from src.tools import add_processing_node, update_node_config, delete_node, connect_nodes, disconnect_nodes, insert_and_rewire_node

def setup_mock_state() -> AgentState:
    return {
        "raw_nodes": [
            {"id": "n1", "type": "input", "data": {"label": "Start"}, "position": {"x": 0, "y": 0}},
            {"id": "n2", "type": "output", "data": {"label": "End", "prompt": "{{n1.payload.text}}"}, "position": {"x": 200, "y": 0}}
        ],
        "raw_edges": [
            {"id": "e1", "source": "n1", "target": "n2"}
        ],
        "sidecar_registry": {},
        "messages": [],
        "user_query": "",
        "layout_needed": False,
        "semantic_view": ""
    }

def test_add_processing_node():
    state = setup_mock_state()
    result = add_processing_node.func(node_type="process", prev_node_id="n1", config='{"key": "value"}', state=state)
    
    assert state["layout_needed"] is True
    assert len(state["raw_nodes"]) == 3
    assert len(state["raw_edges"]) == 2
    
    # Check if the new node was inserted and edges updated
    new_node = next(n for n in state["raw_nodes"] if n["type"] == "process")
    assert new_node["data"] == {"key": "value"}
    
    # Check edges: n1 -> new_node and new_node -> n2
    edge_to_new = next((e for e in state["raw_edges"] if e["target"] == new_node["id"]), None)
    assert edge_to_new is not None
    assert edge_to_new["source"] == "n1"

def test_delete_node_with_dependency_check():
    state = setup_mock_state()
    
    # Try to delete n1, which is referenced by n2
    result = delete_node.func(node_id="n1", state=state)
    assert "Error: Cannot delete node n1 because its outputs are referenced by downstream nodes: n2" in result
    
    # Update n2 to remove reference
    update_node_config.func(node_id="n2", config_key="prompt", config_value="no reference", state=state)
    
    # Try delete again
    result = delete_node.func(node_id="n1", state=state)
    assert "Deleted node n1" in result
    assert len(state["raw_nodes"]) == 1
    assert state["layout_needed"] is True

def test_insert_and_rewire_node():
    state = setup_mock_state()
    result = insert_and_rewire_node.func(
        node_type="llm", 
        between_source_id="n1", 
        and_target_id="n2", 
        config='{"model": "gpt-4"}', 
        state=state
    )
    
    assert state["layout_needed"] is True
    assert len(state["raw_nodes"]) == 3
    assert len(state["raw_edges"]) == 2
    
    new_node = next(n for n in state["raw_nodes"] if n["type"] == "llm")
    
    # Original edge e1 should be gone
    assert not any(e["id"] == "e1" for e in state["raw_edges"])
    
    # New edges should connect n1 -> new_node -> n2
    assert any(e["source"] == "n1" and e["target"] == new_node["id"] for e in state["raw_edges"])
    assert any(e["source"] == new_node["id"] and e["target"] == "n2" for e in state["raw_edges"])

if __name__ == "__main__":
    test_add_processing_node()
    test_delete_node_with_dependency_check()
    test_insert_and_rewire_node()
    print("All tool tests passed!")
