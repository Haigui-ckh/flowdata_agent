# 图数据处理优化与工作流引擎设计文档

## 1. 背景与挑战

在实际生产环境中，基于 LLM 操作 React Flow 等图结构数据时，面临两个核心挑战：
1. **生产数据的复杂性（视觉噪音干扰）**：真实的 React Flow JSON 包含大量前端视觉元数据（如 `positionAbsolute`, `dragging`, `className`, `parentNode` 等）。直接暴露给 LLM 会导致 Token 消耗巨大并引发严重的模型幻觉。
2. **隐式数据引用（工作流引擎难题）**：节点之间除了显式的边（控制流），还存在隐式的数据变量引用（数据流）。例如，下游节点可能在其配置中通过 `{{node_A.output.result}}` 引用上游节点的数据。如果 Agent 在增删节点时破坏了这种隐式关联，将导致最终生成的流程无法在真实业务中运行。

---

## 2. 架构设计

### 2.1 “影子字典”模式（Sidecar Registry）与双向数据绑定
实现绝对的“读写分离”，隔离视觉状态与业务逻辑。
* **降维表达**：在数据进入 Agent 前，剥离所有的视觉元数据，仅保留 LLM 需要的“业务拓扑”和“业务配置”。对于复杂的 Group/Sub-flow 结构，转化为树状嵌套关系（引入 `children` 属性）。
* **影子存储**：被剥离的前端状态以 `node_id` 和 `edge_id` 为 Key 缓存在 Agent 内存中，对 LLM 隐身。
* **增量更新与安全水合（Rehydration）**：LLM 仅通过 Tool 输出动作（Action）。执行器更新底层业务数据后，在最终输出前，将业务数据与“影子字典”重新合并（Merge），确保生成的 JSON 100% 生产可用。

### 2.2 作用域感知（Scope-Aware）的上下文机制
解决隐式数据引用的问题，将变量作用域显式化。
* **声明式 I/O Schema**：为每个节点增加 `inputs_refs`（当前引用的变量）和 `produces`（本节点产出的变量签名）。
* **可用上下文池（Variable Pool）**：基于有向无环图（DAG）的特性，通过拓扑排序计算出当前节点可用的所有上游节点变量签名，并以 `available_context` 的形式暴露给模型，限制其只能使用合法的变量。

---

## 3. 工程实现方案

### 3.1 序列化模块改造 (`serializer.py`)
1. **引入拓扑排序**：顺着数据流方向遍历图节点，收集上游节点的 `produces` 签名，注入到当前节点的 `available_context` 字段中。对于全局变量，统一挂载在虚拟的 `env.*` 或 `payload.*` 命名空间下。
2. **表达式解析器**：通过正则表达式扫描节点 `data` 中的模板字符串（如 `{{...}}`），自动生成该节点的 `inputs_refs` 列表，供 LLM 分析依赖关系。

**数据结构示例**：
```json
{
  "id": "node_C",
  "type": "llm_processor",
  "config": { "prompt": "Translate {{node_A.output.text}}" },
  "inputs_refs": ["node_A.output.text"],
  "available_context": ["env.*", "node_A.output.* (String)"],
  "produces": ["node_C.output.result (String)"],
  "next": ["node_D"]
}
```

### 3.2 工具链与执行器防呆设计 (`tools.py`)
1. **智能插入与重连**：设计高级宏指令工具（如 `insert_and_rewire_node`），不仅负责物理上的连线打断与重连，还负责引导 LLM 更新下游节点的数据引用路径。
2. **断链保护（静态依赖检查）**：在 `delete_node` 等破坏性操作中加入依赖校验。
   * **实现逻辑**：遍历所有后续节点的 `inputs_refs`。如果发现有节点依赖了即将被删除的节点，直接抛出异常文本（如 *"Error: Cannot delete Node_A because its outputs are referenced by Node_C..."*）。
   * **机制**：通过工具报错强制 LLM 触发自我修正（Self-Correction），要求其先调用 `update_node_config` 清理下游引用，再执行删除操作。