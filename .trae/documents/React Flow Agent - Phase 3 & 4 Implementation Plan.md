I will continue with Phase 3 (Tool Chain Development) and Phase 4 (Agent Orchestration).

### Phase 3: Semantic Tool Chain (`src/tools.py`)
I will implement the MCP-style tools that manipulate the `AgentState`.
1.  **`add_processing_node`**:
    *   **Logic**: Generate a new node ID, create a node dictionary, create an edge from the previous node to the new node, and append to `raw_nodes`/`raw_edges`.
    *   **Side Effect**: Set `layout_needed = True`.
2.  **`update_node_config`**:
    *   **Logic**: Find the node by ID and update its `data` dictionary.
    *   **Side Effect**: `layout_needed` remains `False`.
3.  **`delete_node`**:
    *   **Logic**: Remove the node and any connected edges. Reconnect predecessors to successors (optional, but good for UX) or just leave it broken. For simplicity, I will just remove the node and edges first.
    *   **Side Effect**: Set `layout_needed = True`.
4.  **`layout_graph`**:
    *   **Logic**: A mock layout engine (since `dagre`/`networkx` layout requires more complex setup, I'll implement a placeholder that "simulates" layout calculation or does a simple X-shift).
    *   **Side Effect**: Reset `layout_needed = False`.

### Phase 4: Agent Orchestration (`src/agent.py`)
I will build the LangGraph workflow.
1.  **Nodes**:
    *   **`analyzer`**: Uses the LLM to understand the user query and decide which tools to call. It sees the `semantic_view`.
    *   **`executor`**: The `ToolNode` that executes the tools.
    *   **`layout_manager`**: Checks `layout_needed`. If True, calls the layout engine.
2.  **Graph**:
    *   `Start` -> `Analyzer` -> `Executor` -> `Tools` -> `Executor` (ReAct loop)
    *   When `Executor` is done -> `LayoutManager` -> `End`

### File Structure Update
```
src/
  ...
  tools.py       # New: MCP tools
  agent.py       # New: LangGraph definition
  utils.py       # New: Helper functions (ID generation, etc.)
tests/
  test_tools.py  # New: Verify tool logic
  test_agent.py  # New: Verify full flow
```

I will start by implementing `src/tools.py` and verifying them.