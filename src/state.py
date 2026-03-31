from typing import TypedDict, List, Dict, Any, Annotated
import operator
from langchain_core.messages import BaseMessage

class AgentState(TypedDict):
    # Raw Data Area (React Flow)
    raw_nodes: List[Dict[str, Any]]
    raw_edges: List[Dict[str, Any]]
    
    # Sidecar Registry (Visual Metadata & Frontend State)
    # Mapping of node_id/edge_id to their frontend-specific properties
    sidecar_registry: Dict[str, Dict[str, Any]]
    
    # Context Area
    messages: Annotated[List[BaseMessage], operator.add]
    user_query: str
    
    # ReAct & Reflection Variables
    plan: List[str]            # The overall execution plan
    current_step: str          # The specific step being executed right now
    reflection: str            # Feedback from the Reflector if an error occurred
    error_count: int           # Number of consecutive errors to trigger rollback
    history_snapshot: str      # JSON string snapshot of raw_nodes and raw_edges for rollback
    
    # Control Flags
    layout_needed: bool  # Default: False. True triggers re-layout.
    semantic_view: str   # Cleaned TS-like representation
