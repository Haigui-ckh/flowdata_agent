import sys
import os
import json
import pytest

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.state import AgentState
from src.serializer import serialize_graph, extract_inputs_refs

def test_extract_inputs_refs():
    data = {
        "prompt": "Translate {{node_A.output.text}} to {{env.TARGET_LANG}}",
        "nested": {
            "key": "Value with {{node_B.output.result}}"
        }
    }
    refs = extract_inputs_refs(data)
    assert len(refs) == 3
    assert "node_A.output.text" in refs
    assert "env.TARGET_LANG" in refs
    assert "node_B.output.result" in refs

def test_serialize_graph_with_sidecar_and_context():
    state: AgentState = {
        "raw_nodes": [
            {
                "id": "node_1",
                "type": "input",
                "data": {"label": "Start"},
                "position": {"x": 100, "y": 200},
                "className": "custom-node"
            },
            {
                "id": "node_2",
                "type": "llm",
                "data": {"prompt": "Hello {{node_1.payload.text}}"},
                "position": {"x": 300, "y": 200}
            }
        ],
        "raw_edges": [
            {
                "id": "e1-2",
                "source": "node_1",
                "target": "node_2",
                "animated": True
            }
        ],
        "messages": [],
        "user_query": "",
        "layout_needed": False,
        "semantic_view": ""
    }
    
    result_json = serialize_graph(state)
    result = json.loads(result_json)
    
    # 1. Check Sidecar Registry
    assert "sidecar_registry" in state
    assert "position" not in state["raw_nodes"][0]
    assert "className" not in state["raw_nodes"][0]
    assert state["sidecar_registry"]["node_1"]["position"] == {"x": 100, "y": 200}
    assert state["sidecar_registry"]["node_1"]["className"] == "custom-node"
    assert state["sidecar_registry"]["e1-2"]["animated"] is True
    
    # 2. Check Semantic View
    assert len(result) == 2
    
    # Node 1
    n1 = result[0]
    assert n1["id"] == "node_1"
    assert "position" not in n1
    assert "node_1.payload.*" in n1["produces"]
    assert n1["next"] == ["node_2"]
    
    # Node 2
    n2 = result[1]
    assert n2["id"] == "node_2"
    assert "node_1.payload.text" in n2["inputs_refs"]
    assert "node_1.payload.*" in n2["available_context"] # Because node_1 is upstream
    assert "node_2.output.result" in n2["produces"]

if __name__ == "__main__":
    test_extract_inputs_refs()
    test_serialize_graph_with_sidecar_and_context()
    print("All serializer tests passed!")
