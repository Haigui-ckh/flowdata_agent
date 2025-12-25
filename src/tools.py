from typing import List, Dict, Any, Optional, Annotated
from langchain_core.tools import tool, InjectedToolArg
from src.state import AgentState
from src.utils import generate_id
import json

@tool
def add_processing_node(
    node_type: str, 
    prev_node_id: str, 
    config: str, 
    state: Annotated[dict, InjectedToolArg] = None
) -> str:
    """
    Adds a new processing node after the specified previous node.
    
    Args:
        node_type: The type of the node.
        prev_node_id: The ID of the node to connect from.
        config: A JSON string representing the configuration.
        state: The shared agent state (injected).
    """
    # NOTE: state is ignored in the schema sent to LLM, but used in execution.
    
    if state is None:
        return "Error: State is missing."
    try:
        config_dict = json.loads(config)
    except json.JSONDecodeError:
        return "Error: Config must be a valid JSON string."
    except TypeError:
        # Fallback if config is already a dict (though type hint says str)
        if isinstance(config, dict):
            config_dict = config
        else:
            return "Error: Invalid config format."

    # 1. Generate ID & Node Dict
    new_node_id = generate_id(node_type)
    new_node = {
        "id": new_node_id,
        "type": node_type,
        "data": config_dict,
        "position": {"x": 0, "y": 0} # Default position, will be fixed by layout
    }
    
    # 2. Update raw_nodes
    state["raw_nodes"].append(new_node)
    
    # 3. Handle Edges (Insertion Logic)
    # Find all existing edges coming OUT of prev_node_id
    outgoing_edges = [e for e in state["raw_edges"] if e["source"] == prev_node_id]
    
    # Relink them to start from new_node_id instead
    for edge in outgoing_edges:
        edge["source"] = new_node_id
        # Note: We keep the same edge ID for simplicity, or we could regenerate it.
        # Ideally, edge IDs should reflect source-target.
        # But changing IDs requires removing and adding.
        # Let's just update the source for now.
    
    # Create NEW Edge (prev -> new)
    new_edge_id = f"e{prev_node_id}-{new_node_id}"
    new_edge = {
        "id": new_edge_id,
        "source": prev_node_id,
        "target": new_node_id
    }
    state["raw_edges"].append(new_edge)
    
    # 4. Mark Dirty
    state["layout_needed"] = True
    
    return f"Successfully added node {new_node_id} ({node_type}) after {prev_node_id}. Relinked {len(outgoing_edges)} downstream edges."

@tool
def update_node_config(
    node_id: str, 
    config_key: str, 
    config_value: Any, 
    state: Annotated[dict, InjectedToolArg] = None
) -> str:
    """
    Updates a specific configuration key for a node.
    
    Args:
        node_id: The ID of the node to update.
        config_key: The key in the data dictionary to update.
        config_value: The new value.
        state: The shared agent state.
    """
    if state is None:
        return "Error: State is missing."
    # 1. Find node
    node = next((n for n in state["raw_nodes"] if n["id"] == node_id), None)
    if not node:
        return f"Error: Node {node_id} not found."
    
    # 2. Update data
    if "data" not in node:
        node["data"] = {}
    node["data"][config_key] = config_value
    
    # 3. layout_needed remains unchanged (False)
    
    return f"Updated {node_id} config '{config_key}' to {config_value}."

@tool
def delete_node(node_id: str, state: Annotated[dict, InjectedToolArg] = None) -> str:
    """
    Deletes a node and its connected edges.
    
    Args:
        node_id: The ID of the node to delete.
        state: The shared agent state.
    """
    if state is None:
        return "Error: State is missing."
    # 1. Remove Node
    original_count = len(state["raw_nodes"])
    state["raw_nodes"] = [n for n in state["raw_nodes"] if n["id"] != node_id]
    
    if len(state["raw_nodes"]) == original_count:
        return f"Error: Node {node_id} not found."

    # 2. Remove Edges
    state["raw_edges"] = [
        e for e in state["raw_edges"] 
        if e["source"] != node_id and e["target"] != node_id
    ]
    
    # 3. Mark Dirty
    state["layout_needed"] = True
    
    return f"Deleted node {node_id} and connected edges."

def run_layout(state: AgentState) -> AgentState:
    """
    Simple layout engine simulation.
    Arranges nodes in a horizontal line based on connection order for demo purposes.
    """
    if not state.get("layout_needed", False):
        return state

    print("--- Running Layout Engine ---")
    
    # Very naive layout: just place them in list order for now
    # In a real app, we would do topological sort or use Dagre
    x_offset = 0
    y_offset = 0
    spacing = 200
    
    # Create a map for quick lookup
    node_map = {n["id"]: n for n in state["raw_nodes"]}
    
    # Simple placement loop (just to change X/Y)
    for i, node in enumerate(state["raw_nodes"]):
        node["position"] = {"x": i * spacing, "y": 0}
        
    state["layout_needed"] = False
    return state
