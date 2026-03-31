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

    print(f"[Tool Execution] add_processing_node called with: node_type={node_type}, prev_node_id={prev_node_id}, config={config}")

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
    
    result = f"Successfully added node {new_node_id} ({node_type}) after {prev_node_id}. Relinked {len(outgoing_edges)} downstream edges."
    print(f"[Tool Execution] add_processing_node completed: {result}")
    return result

@tool
def update_node_config(
    node_id: str, 
    config_key: str, 
    config_value: Any, 
    state: Annotated[dict, InjectedToolArg] = None
) -> str:
    """
    Updates a specific configuration key for a node.
    If the key is nested, it updates the top-level key. 
    (For deeper nesting, provide the full sub-dictionary or list).
    
    Args:
        node_id: The ID of the node to update.
        config_key: The key in the data dictionary to update.
        config_value: The new value.
        state: The shared agent state.
    """
    if state is None:
        return "Error: State is missing."
    
    print(f"[Tool Execution] update_node_config called with: node_id={node_id}, config_key={config_key}")

    # 1. Find node
    node = next((n for n in state["raw_nodes"] if n["id"] == node_id), None)
    if not node:
        return f"Error: Node {node_id} not found."
    
    # 2. Update data
    if "data" not in node:
        node["data"] = {}
        
    # Handle stringified JSON for complex objects like lists/dicts
    if isinstance(config_value, str):
        try:
            # Try parsing it to see if the LLM sent a stringified JSON array/object
            parsed_val = json.loads(config_value)
            if isinstance(parsed_val, (dict, list)):
                config_value = parsed_val
        except json.JSONDecodeError:
            pass # Keep as string if it's just regular string code
            
    node["data"][config_key] = config_value
    
    # 3. layout_needed remains unchanged (False)
    
    result = f"Updated {node_id} config '{config_key}'."
    print(f"[Tool Execution] update_node_config completed: {result}")
    return result

@tool
def delete_node(
    node_id: str, 
    repair_connections: bool = False,
    state: Annotated[dict, InjectedToolArg] = None
) -> str:
    """
    Deletes a node and its connected edges.
    
    Args:
        node_id: The ID of the node to delete.
        repair_connections: If true, connects incoming edges to outgoing edges before deleting.
        state: The shared agent state.
    """
    if state is None:
        return "Error: State is missing."

    print(f"[Tool Execution] delete_node called with: node_id={node_id}, repair={repair_connections}")

    # 1. Check Node Exists
    node = next((n for n in state["raw_nodes"] if n["id"] == node_id), None)
    if not node:
        return f"Error: Node {node_id} not found."

    # 1.5 Dependency Check (Prevent Dangling References)
    # Import extract_inputs_refs locally to avoid circular imports if any
    from src.serializer import extract_inputs_refs
    
    dependent_nodes = []
    for n in state["raw_nodes"]:
        if n["id"] == node_id:
            continue
        refs = extract_inputs_refs(n.get("data", {}))
        # Check if any reference starts with the node_id being deleted
        if any(ref.startswith(f"{node_id}.") for ref in refs):
            dependent_nodes.append(n["id"])
            
    if dependent_nodes:
        deps_str = ", ".join(dependent_nodes)
        return f"Error: Cannot delete node {node_id} because its outputs are referenced by downstream nodes: {deps_str}. Please update their configurations to remove these references before deleting."

    # 2. Repair Logic (if requested)
    repaired_count = 0
    if repair_connections:
        incoming_sources = [e["source"] for e in state["raw_edges"] if e["target"] == node_id]
        outgoing_targets = [e["target"] for e in state["raw_edges"] if e["source"] == node_id]
        
        for source in incoming_sources:
            for target in outgoing_targets:
                # Check if edge already exists to avoid duplicates
                exists = any(e["source"] == source and e["target"] == target for e in state["raw_edges"])
                if not exists:
                    new_edge_id = f"e{source}-{target}"
                    state["raw_edges"].append({
                        "id": new_edge_id,
                        "source": source,
                        "target": target
                    })
                    repaired_count += 1

    # 3. Remove Node
    state["raw_nodes"] = [n for n in state["raw_nodes"] if n["id"] != node_id]

    # 4. Remove Edges
    state["raw_edges"] = [
        e for e in state["raw_edges"] 
        if e["source"] != node_id and e["target"] != node_id
    ]
    
    # 5. Mark Dirty
    state["layout_needed"] = True
    
    msg = f"Deleted node {node_id}."
    if repair_connections:
        msg += f" Repaired {repaired_count} connections."
    return msg

@tool
def connect_nodes(
    source_node_id: str, 
    target_node_id: str, 
    state: Annotated[dict, InjectedToolArg] = None
) -> str:
    """
    Connects two existing nodes with a directed edge.
    
    Args:
        source_node_id: The ID of the source node.
        target_node_id: The ID of the target node.
        state: The shared agent state.
    """
    if state is None:
        return "Error: State is missing."
        
    print(f"[Tool Execution] connect_nodes called: {source_node_id} -> {target_node_id}")

    # 1. Validate Nodes
    nodes = {n["id"] for n in state["raw_nodes"]}
    if source_node_id not in nodes:
        return f"Error: Source node {source_node_id} not found."
    if target_node_id not in nodes:
        return f"Error: Target node {target_node_id} not found."
    
    # 2. Check if edge exists
    exists = any(e["source"] == source_node_id and e["target"] == target_node_id for e in state["raw_edges"])
    if exists:
        return f"Edge from {source_node_id} to {target_node_id} already exists."
        
    # 3. Create Edge
    new_edge_id = f"e{source_node_id}-{target_node_id}"
    state["raw_edges"].append({
        "id": new_edge_id,
        "source": source_node_id,
        "target": target_node_id
    })
    
    state["layout_needed"] = True
    return f"Connected {source_node_id} to {target_node_id}."

@tool
def disconnect_nodes(
    source_node_id: str, 
    target_node_id: str, 
    state: Annotated[dict, InjectedToolArg] = None
) -> str:
    """
    Removes the directed edge between two nodes.
    
    Args:
        source_node_id: The ID of the source node.
        target_node_id: The ID of the target node.
        state: The shared agent state.
    """
    if state is None:
        return "Error: State is missing."
        
    print(f"[Tool Execution] disconnect_nodes called: {source_node_id} -x-> {target_node_id}")

    original_count = len(state["raw_edges"])
    state["raw_edges"] = [
        e for e in state["raw_edges"] 
        if not (e["source"] == source_node_id and e["target"] == target_node_id)
    ]
    
    if len(state["raw_edges"]) == original_count:
        return f"Error: Edge from {source_node_id} to {target_node_id} not found."
        
    state["layout_needed"] = True
    return f"Disconnected {source_node_id} from {target_node_id}."

@tool
def insert_and_rewire_node(
    node_type: str,
    between_source_id: str,
    and_target_id: str,
    config: str,
    state: Annotated[dict, InjectedToolArg] = None
) -> str:
    """
    Inserts a new node between an existing source and target node, breaking their direct connection.
    This is a macro tool that combines adding a node and reconnecting edges safely.
    
    Args:
        node_type: The type of the new node to insert.
        between_source_id: The ID of the upstream node.
        and_target_id: The ID of the downstream node.
        config: A JSON string representing the new node's configuration.
        state: The shared agent state.
    """
    if state is None:
        return "Error: State is missing."

    print(f"[Tool Execution] insert_and_rewire_node called: {between_source_id} -> [new {node_type}] -> {and_target_id}")

    try:
        config_dict = json.loads(config)
    except json.JSONDecodeError:
        return "Error: Config must be a valid JSON string."
    except TypeError:
        if isinstance(config, dict):
            config_dict = config
        else:
            return "Error: Invalid config format."

    # 1. Verify source and target exist
    nodes = {n["id"]: n for n in state["raw_nodes"]}
    if between_source_id not in nodes:
        return f"Error: Source node {between_source_id} not found."
    if and_target_id not in nodes:
        return f"Error: Target node {and_target_id} not found."

    # 2. Check if direct edge exists
    direct_edge = next((e for e in state["raw_edges"] if e["source"] == between_source_id and e["target"] == and_target_id), None)
    if not direct_edge:
        return f"Error: No direct edge found between {between_source_id} and {and_target_id} to break."

    # 3. Create new node
    new_node_id = generate_id(node_type)
    new_node = {
        "id": new_node_id,
        "type": node_type,
        "data": config_dict,
        # Real position will be calculated by layout engine or recovered from sidecar
        "position": {"x": 0, "y": 0} 
    }
    state["raw_nodes"].append(new_node)

    # 4. Rewire edges
    # Remove direct edge
    state["raw_edges"] = [e for e in state["raw_edges"] if e["id"] != direct_edge["id"]]
    
    # Add new edges
    state["raw_edges"].extend([
        {
            "id": f"e{between_source_id}-{new_node_id}",
            "source": between_source_id,
            "target": new_node_id
        },
        {
            "id": f"e{new_node_id}-{and_target_id}",
            "source": new_node_id,
            "target": and_target_id
        }
    ])

    state["layout_needed"] = True
    
    return f"Successfully inserted node {new_node_id} ({node_type}) between {between_source_id} and {and_target_id}. Note: You may need to update {and_target_id}'s config to reference {new_node_id}'s outputs."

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
    print("[Tool Execution] run_layout completed")
    return state
