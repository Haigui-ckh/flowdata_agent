# TreeData Agent

TreeData Agent is an intelligent orchestration engine built with [LangGraph](https://langchain-ai.github.io/langgraph/) and [LangChain](https://www.langchain.com/). It is designed to manage and manipulate **React Flow** graph structures through natural language commands, ensuring topological consistency and automatic layout adjustments.

## Features

- **Intelligent Graph Manipulation**: Leverages LLMs (via OpenAI) to interpret user requests and perform complex graph operations.
- **Smart Node Insertion**: The `add_processing_node` tool automatically handles edge relinking, allowing for true insertion of nodes into existing flows without creating unintended forks.
- **State Management**: robustly tracks:
  - `raw_nodes` & `raw_edges`: The underlying graph data model.
  - `semantic_view`: A serialized representation for the LLM.
  - `layout_needed`: Flags when the frontend should re-calculate the graph layout.
  - `messages`: Full conversation history with the user.
- **Tools**:
  - `add_processing_node`: Adds new processing nodes and maintains graph connectivity.
  - `update_node_config`: Modifies configuration parameters of existing nodes.
  - `delete_node`: Removes nodes and their associated edges.

## Installation

1.  **Clone the repository**:
    ```bash
    git clone https://github.com/Haigui-ckh/flowdata_agent.git
    cd treedata_agent
    ```

2.  **Install dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Environment Setup**:
    Ensure you have your OpenAI API key set in your environment variables:
    ```bash
    export OPENAI_API_KEY="sk-..."
    ```

## Usage

### Running Tests
The project includes a comprehensive test suite to verify agent logic and graph topology.

```bash
# Run all tests
pytest

# Run the real execution simulation
pytest tests/test_real_execution.py
```

### Core Logic
The main agent logic resides in `src/agent.py`, which defines the `analyzer_node` responsible for decision making. Tools are defined in `src/tools.py`.

## Project Structure

- `src/`: Source code for the agent, tools, and state management.
  - `agent.py`: LangGraph state graph definition and analyzer logic.
  - `tools.py`: Implementation of graph manipulation tools.
  - `state.py`: TypedDict definition for `AgentState`.
  - `serializer.py`: Helper to convert graph state to a semantic string for the LLM.
- `tests/`: Unit and integration tests.
