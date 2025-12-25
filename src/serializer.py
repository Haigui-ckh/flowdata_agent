import json
from typing import Dict, List, Any
from src.state import AgentState

def build_adjacency_map(edges: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    """
    Builds a map of source_node_id -> list of target_node_ids
    """
    adj_map = {}
    for edge in edges:
        source = edge.get("source")
        target = edge.get("target")
        if source and target:
            if source not in adj_map:
                adj_map[source] = []
            adj_map[source].append(target)
    return adj_map

def simplify_node(node: Dict[str, Any], next_nodes: List[str]) -> Dict[str, Any]:
    """
    Converts a raw React Flow node into a semantic interface.
    Removes visual properties like position, style, handleId.
    """
    # Extract core fields
    node_id = node.get("id")
    node_type = node.get("type", "default")
    data = node.get("data", {})
    
    # Create semantic representation
    semantic_node = {
        "id": node_id,
        "type": node_type,
        "config": data,
        "next": next_nodes
    }
    
    return semantic_node

def serialize_graph(state: AgentState) -> str:
    """
    Main entry point for serialization.
    Converts the raw graph in state to a TypeScript-like JSON string.
    """
    raw_nodes = state.get("raw_nodes", [])
    raw_edges = state.get("raw_edges", [])
    
    # 1. Build Adjacency Map
    adj_map = build_adjacency_map(raw_edges)
    
    # 2. Map raw_nodes to specific Interface
    simplified_nodes = []
    for node in raw_nodes:
        node_id = node.get("id")
        next_nodes = adj_map.get(node_id, [])
        simplified_nodes.append(simplify_node(node, next_nodes))
        
    # 3. Return JSON string
    return json.dumps(simplified_nodes, indent=2)
