from typing import TypedDict, List, Dict, Any, Annotated
import operator
from langchain_core.messages import BaseMessage

class AgentState(TypedDict):
    # Raw Data Area (React Flow)
    raw_nodes: List[Dict[str, Any]]
    raw_edges: List[Dict[str, Any]]
    
    # Context Area
    messages: Annotated[List[BaseMessage], operator.add]
    user_query: str
    
    # Control Flags
    layout_needed: bool  # Default: False. True triggers re-layout.
    semantic_view: str   # Cleaned TS-like representation
