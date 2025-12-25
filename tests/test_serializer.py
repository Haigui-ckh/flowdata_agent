import sys
import os
import json

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.state import AgentState
from src.serializer import serialize_graph

def test_serialize_graph_simple_flow():
    # Mock Data
    raw_nodes = [
        {
            "id": "1",
            "type": "input",
            "data": {"label": "Start"},
            "position": {"x": 0, "y": 0}
        },
        {
            "id": "2",
            "type": "process",
            "data": {"model": "gpt-4"},
            "position": {"x": 100, "y": 0}
        },
        {
            "id": "3",
            "type": "output",
            "data": {"label": "End"},
            "position": {"x": 200, "y": 0}
        }
    ]
    
    raw_edges = [
        {"id": "e1-2", "source": "1", "target": "2"},
        {"id": "e2-3", "source": "2", "target": "3"}
    ]
    
    state: AgentState = {
        "raw_nodes": raw_nodes,
        "raw_edges": raw_edges,
        "messages": [],
        "user_query": "",
        "layout_needed": False,
        "semantic_view": ""
    }
    
    # Execute Serialization
    result_json = serialize_graph(state)
    result = json.loads(result_json)
    
    # Assertions
    assert len(result) == 3
    
    # Check Node 1 (Start)
    node1 = next(n for n in result if n["id"] == "1")
    assert node1["type"] == "input"
    assert node1["config"] == {"label": "Start"}
    assert node1["next"] == ["2"]
    assert "position" not in node1
    
    # Check Node 2 (Process)
    node2 = next(n for n in result if n["id"] == "2")
    assert node2["type"] == "process"
    assert node2["config"] == {"model": "gpt-4"}
    assert node2["next"] == ["3"]
    
    # Check Node 3 (End)
    node3 = next(n for n in result if n["id"] == "3")
    assert node3["type"] == "output"
    assert node3["next"] == []

def test_serialize_graph_branching():
    # Mock Branching Data (1 -> 2, 1 -> 3)
    raw_nodes = [
        {"id": "1", "type": "start", "data": {}, "position": {"x": 0, "y": 0}},
        {"id": "2", "type": "pathA", "data": {}, "position": {"x": 100, "y": -50}},
        {"id": "3", "type": "pathB", "data": {}, "position": {"x": 100, "y": 50}}
    ]
    
    raw_edges = [
        {"source": "1", "target": "2"},
        {"source": "1", "target": "3"}
    ]
    
    state: AgentState = {
        "raw_nodes": raw_nodes,
        "raw_edges": raw_edges,
        "messages": [],
        "user_query": "",
        "layout_needed": False,
        "semantic_view": ""
    }
    
    result_json = serialize_graph(state)
    result = json.loads(result_json)
    
    node1 = next(n for n in result if n["id"] == "1")
    # Order of next depends on processing, but should contain both
    assert set(node1["next"]) == {"2", "3"}

if __name__ == "__main__":
    test_serialize_graph_simple_flow()
    test_serialize_graph_branching()
    print("All tests passed!")
