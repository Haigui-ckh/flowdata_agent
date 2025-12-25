---

# 项目开发大纲：React Flow 智能编排 Agent

## 1. 项目简介 (Project Overview)

本项目旨在构建一个基于 Python 的智能后端 Agent，能够理解 React Flow 的图元数据（JSON），并根据用户的自然语言指令对工作流进行修改。
核心能力包括：

* **语义理解**：将复杂的 JSON 图数据转化为 LLM 易读的 TypeScript 伪代码格式。
* **混合操作规划**：区分“结构变更”（增删节点/连线）与“属性变更”（修改参数）。
* **性能优化**：通过“脏标记（Dirty Flag）”机制，仅在必要时触发昂贵的自动布局计算。
* **精准执行**：封装 MCP 风格的业务工具，而非通用的 JSON 编辑工具。

---

## 2. 架构设计 (System Architecture)

### 2.1 技术栈

* **Language**: Python 3.10+
* **Orchestration**: LangGraph (状态机管理)
* **LLM Interface**: LangChain (`init_chat_model` API)
* **Graph Logic**: NetworkX (辅助计算), Dagre (可选，用于布局模拟)
* **Data Schema**: Pydantic & TypedDict

### 2.2 核心流程 (The Workflow)

遵循 **Read-Plan-Execute-Refine** 循环：

1. **Input**: 接收前端 React Flow 数据 + 用户 Query。
2. **Serialize**: 数据清洗，生成语义化视图（Semantic View）。
3. **Analyze**: LLM 分析意图，拆解步骤。
4. **Execute**: 循环调用工具修改内部状态。
5. **Refine**: 检查 `layout_needed` 标记，决定是否重排坐标。
6. **Output**: 返回更新后的 React Flow 数据。

---

## 3. 关键模块详细设计 (Detailed Design)

### 3.1 全局状态定义 (State Management)

使用 `TypedDict` 定义 Agent 在各个节点间传递的上下文。

**关键技术点**：引入 `layout_needed` 脏标记。

```python
from typing import TypedDict, List, Dict, Any, Annotated
import operator

class AgentState(TypedDict):
    # 原始数据区
    raw_nodes: List[Dict[str, Any]]  # React Flow nodes
    raw_edges: List[Dict[str, Any]]  # React Flow edges
    
    # 上下文区
    messages: Annotated[List[Any], operator.add] # Chat history
    user_query: str 
    
    # 控制标志区
    layout_needed: bool  # Default: False. True triggers re-layout.
    semantic_view: str   # Cleaned TS-like representation

```

### 3.2 模型配置抽象 (Configuration)

解耦模型配置，支持动态切换。

```python
from langchain.chat_models import init_chat_model

# config.py
MODEL_CONFIG = {
    "model": "gpt-4o",
    "model_provider": "openai",
    "temperature": 0
}

def get_llm():
    return init_chat_model(**MODEL_CONFIG)

```

### 3.3 语义序列化 (Semantic Serialization)

实现“代码类比法”，将图转化为 TypeScript 接口形式。

**策略**：

* 构建邻接表（Adjacency List）以表达 `next_steps`。
* 移除 `position`, `style`, `handleId` 等视觉噪音。
* 将 UUID 映射为语义化 ID（可选，视复杂度而定）。

```python
def serialize_graph(state: AgentState) -> Dict:
    # 伪代码逻辑
    # 1. Build Adjacency Map from raw_edges
    # 2. Map raw_nodes to specific Interface:
    #    { id: "node_1", type: "LLM", config: {...}, next: ["node_2"] }
    # 3. state["semantic_view"] = json.dumps(simplified_nodes, indent=2)
    pass

```

### 3.4 MCP 风格工具集 (Semantic Tools)

封装具有业务含义的原子操作，并处理**副作用（Side Effects）**。

**关键规则**：

* **结构类工具** (e.g., `add_node`) -> 设置 `state["layout_needed"] = True`
* **属性类工具** (e.g., `update_config`) -> 保持 `state["layout_needed"]` 不变

```python
from langchain_core.tools import tool

@tool
def add_processing_node(node_type: str, prev_node_id: str, state: AgentState):
    """
    业务含义：在指定节点后插入一个新的处理节点。
    副作用：结构改变，触发重排。
    """
    # 1. Generate ID & Node Dict
    # 2. Create Edge (prev -> new)
    # 3. Update raw_nodes / raw_edges
    
    # 关键：标记脏状态
    state["layout_needed"] = True 
    return f"Added {node_type} after {prev_node_id}"

@tool
def update_temperature(node_id: str, temp: float, state: AgentState):
    """
    业务含义：仅修改 LLM 温度。
    副作用：无结构改变，无需重排。
    """
    # 1. Find node
    # 2. Update data.temperature
    # state["layout_needed"] remains False
    return f"Updated {node_id} temperature to {temp}"

```

### 3.5 智能布局引擎 (Smart Layout Engine)

仅在必要时运行。

```python
import networkx as nx

def layout_engine(state: AgentState):
    if not state.get("layout_needed", False):
        return state # Skip if clean

    # 使用 networkx 或 dagre 算法重新计算 x, y
    # ... calculation logic ...
    
    # 重置标记
    state["layout_needed"] = False
    return state

```

---

## 4. LangGraph 编排 (Graph Orchestration)

### 4.1 节点流转图

```mermaid
graph LR
    Start --> Serializer
    Serializer --> Analyzer
    Analyzer --> Executor
    Executor -- Call Tools --> Tools
    Tools --> Executor
    Executor -- Done --> CheckLayout
    CheckLayout -- Yes --> LayoutEngine
    CheckLayout -- No --> End
    LayoutEngine --> End

```

### 4.2 条件边逻辑 (Conditional Logic)

定义 Python 函数控制流转：

```python
def check_layout_condition(state: AgentState):
    if state["layout_needed"]:
        return "layout_engine"
    return END

```

---

## 5. 开发步骤指南 (Implementation Roadmap)

### Phase 1: 基础设施搭建

1. 创建 Python 虚拟环境。
2. 安装 `langgraph`, `langchain`, `networkx`, `pydantic`。
3. 创建 `config.py` 并配置 API Keys。

### Phase 2: 核心数据处理

1. 实现 `serialize_graph` 函数。
2. 编写单元测试：输入 React Flow JSON，断言输出的 TypeScript 伪代码格式正确。

### Phase 3: 工具链开发 (MCP)

1. 实现 `add_node`, `connect_nodes`, `delete_node` (包含 `layout_needed=True`)。
2. 实现 `update_config` (保持 `layout_needed=False`)。
3. 确保工具能正确修改内存中的 `raw_nodes` 和 `raw_edges` 列表。

### Phase 4: Agent 编排

1. 构建 Analyzer Node：编写 Prompt 让 LLM 分析 Query 并输出计划。
2. 构建 Executor Agent：绑定工具，实现 ReAct 循环。
3. 组装 `StateGraph`，连接所有节点。

### Phase 5: 集成与测试

1. 模拟混合场景 Query：“把所有 GPT-3.5 换成 GPT-4 (属性)，并在最后加一个 Save 节点 (结构)”。
2. 验证：
* Agent 是否正确调用了两个不同的工具？
* 最终是否触发了 Layout Engine？
* 如果在仅修改属性的场景下，是否成功跳过了 Layout Engine？