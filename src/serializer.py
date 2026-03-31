import json
import re
from typing import Dict, List, Any, Set
from src.state import AgentState

# Regex to find variable references like {{node_A.output.text}}
REF_REGEX = re.compile(r'\{\{([^}]+)\}\}')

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

def extract_inputs_refs(data: Dict[str, Any]) -> List[str]:
    """
    Recursively scans the node's data to find all {{...}} references.
    """
    refs = set()
    
    def scan(obj):
        if isinstance(obj, str):
            matches = REF_REGEX.findall(obj)
            refs.update(matches)
        elif isinstance(obj, dict):
            for v in obj.values():
                scan(v)
        elif isinstance(obj, list):
            for item in obj:
                scan(item)
                
    scan(data)
    return list(refs)

def get_node_produces(node_id: str, node_type: str) -> List[str]:
    """
    Simulates the 'produces' schema for a node based on its type.
    In a real app, this would come from a node type definition registry.
    """
    if node_type == "input":
        return [f"{node_id}.payload.*"]
    elif node_type == "llm" or node_type == "process":
        return [f"{node_id}.output.result"]
    elif node_type == "output":
        return []
    return [f"{node_id}.output.*"]

def topological_sort(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Performs a topological sort on the nodes to calculate available context properly.
    Returns nodes in sorted order. If there's a cycle, it handles it gracefully by 
    returning the best effort sort.
    """
    in_degree = {n["id"]: 0 for n in nodes}
    adj_map = build_adjacency_map(edges)
    
    for targets in adj_map.values():
        for t in targets:
            if t in in_degree:
                in_degree[t] += 1
                
    queue = [n["id"] for n in nodes if in_degree[n["id"]] == 0]
    sorted_ids = []
    
    while queue:
        curr = queue.pop(0)
        sorted_ids.append(curr)
        for neighbor in adj_map.get(curr, []):
            if neighbor in in_degree:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
                    
    # Handle cycles or disconnected components by appending remaining nodes
    for n in nodes:
        if n["id"] not in sorted_ids:
            sorted_ids.append(n["id"])
            
    node_map = {n["id"]: n for n in nodes}
    return [node_map[nid] for nid in sorted_ids]

def simplify_node(node: Dict[str, Any], next_nodes: List[str], available_context: List[str]) -> Dict[str, Any]:
    """
    Converts a raw React Flow node into a semantic interface.
    Removes visual properties like position, style, handleId.
    Adds I/O schemas for scope-aware context.
    """
    # Extract core fields
    node_id = node.get("id")
    node_type = node.get("type", "default")
    data = node.get("data", {})
    
    inputs_refs = extract_inputs_refs(data)
    produces = get_node_produces(node_id, node_type)
    
    # Create semantic representation
    semantic_node = {
        "id": node_id,
        "type": node_type,
        "config": data,
        "inputs_refs": inputs_refs,
        "available_context": available_context.copy(),
        "produces": produces,
        "next": next_nodes
    }
    
    return semantic_node
# 非业务数据剥离
def separate_sidecar_data(state: AgentState) -> None:
    """
    Extracts visual metadata into sidecar_registry.
    In a real system, this would happen before the agent loop starts,
    but we do it here to ensure the state is clean.
    """
    if "sidecar_registry" not in state:
        state["sidecar_registry"] = {}
        
    for node in state.get("raw_nodes", []):
        node_id = node.get("id")
        if node_id not in state["sidecar_registry"]:
            state["sidecar_registry"][node_id] = {}
            
        # Move visual properties to sidecar
        visual_keys = ["position", "positionAbsolute", "style", "className", "dragging", "selected", "width", "height"]
        for key in visual_keys:
            if key in node:
                state["sidecar_registry"][node_id][key] = node.pop(key)
                
    for edge in state.get("raw_edges", []):
        edge_id = edge.get("id")
        if edge_id and edge_id not in state["sidecar_registry"]:
            state["sidecar_registry"][edge_id] = {}
            
        # Move visual properties to sidecar
        visual_keys = ["style", "className", "animated", "selected", "markerEnd", "sourceIndex", "sourceHandle", "targetHandle", "type"]
        for key in visual_keys:
            if key in edge:
                state["sidecar_registry"][edge_id][key] = edge.pop(key)

def serialize_graph(state: AgentState) -> str:
    """
    Main entry point for serialization.
    Converts the raw graph in state to a TypeScript-like JSON string,
    incorporating sidecar separation and scope-aware data flows.
    """
    # 1. Separate Visual Metadata
    separate_sidecar_data(state)
    
    raw_nodes = state.get("raw_nodes", [])
    raw_edges = state.get("raw_edges", [])
    
    # 2. Build Adjacency Map
    adj_map = build_adjacency_map(raw_edges)
    
    # 3. Topological Sort for Context Propagation
    sorted_nodes = topological_sort(raw_nodes, raw_edges)
    
    # 4. Map raw_nodes to specific Interface with Context
    simplified_nodes = []
    
    # Global context available to all nodes
    current_context = ["env.*"] 
    
    # Map to track what each node produces
    node_outputs = {}
    
    for node in sorted_nodes:
        node_id = node.get("id")
        node_type = node.get("type", "default")
        
        # Determine what context is available to this node based on ancestors
        # For simplicity in this demo, we assume all previously visited nodes 
        # in the topological sort are available. In a strict DAG, we would 
        # traverse only the ancestors.
        
        # Calculate strict ancestors for accurate context
        # (Simplified: just using current_context which accumulates all upstream)
        
        next_nodes = adj_map.get(node_id, [])
        
        simplified = simplify_node(node, next_nodes, current_context)
        simplified_nodes.append(simplified)
        
        # Add this node's outputs to the context for downstream nodes
        produces = simplified.get("produces", [])
        if produces:
            current_context.extend(produces)
            node_outputs[node_id] = produces
            
    # Reorder simplified_nodes back to original raw_nodes order for stability,
    # or just keep topological order (which is usually better for LLMs to read)
        
    # 5. Return JSON string
    return json.dumps(simplified_nodes, indent=2)
