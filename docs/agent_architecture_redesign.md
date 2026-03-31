# Agent 思维模式重构设计文档：ReAct + Function Calling + Reflection

## 1. 背景与痛点分析

当前项目的 Agent 架构本质上是一个**隐式的 ReAct 循环**（Analyzer -> Executor -> Analyzer）。这种基于大模型原生 Tool Calling 的方式在简单场景下能跑通，但在处理复杂的图结构数据（特别是存在隐式数据引用和复杂拓扑变更时）暴露出了明显的局限性：
1. **缺乏显式规划 (Thought & Plan 缺失)**：模型没有空间先写出思考过程和分步计划，遇到复杂指令容易“手忙脚乱”，导致工具调用参数错误或顺序混乱。
2. **错误处理过于被动 (Reflection 缺失)**：工具报错直接塞回给模型，缺乏专门的“反思与纠正”机制，极易陷入死循环（不断尝试相同的错误参数）。
3. **状态极易损坏 (Rollback 缺失)**：执行器直接修改底层图状态，一旦模型调用错误工具破坏了图拓扑，无法回退。

---

## 2. 架构升级方案

为解决上述问题，我们将 Agent 架构升级为工业级的 **ReAct (推理大脑) + 原生 Function Calling (执行手脚) + Reflection (纠错机制)** 范式，并显式引入状态机的多节点协同。

### 2.1 核心状态机设计 (LangGraph 拓扑)

```text
         [User Query]
              │
              ▼
        ┌────────────┐
        │  Planner   │◄───────────────┐ (修正计划/继续执行)
        │ (ReAct-T)  │                │
        └──────┬─────┘                │
               │                      │
               ▼                      │
        ┌────────────┐                │
        │ Action     │                │
        │ Mapper(FC) │                │
        └──────┬─────┘                │
               │                      │
               ▼                      │
        ┌────────────┐          ┌─────┴──────┐
        │  Executor  ├─(Error)─►│ Reflector  │
        │  (Tools)   │          │ (Self-Crit)│
        └──────┬─────┘          └────────────┘
               │
           (Success)
               │
               ▼
        ┌────────────┐
        │ Check Done │──(No)──► [Planner] (进入下一步)
        └──────┬─────┘
               │ (Yes)
               ▼
        ┌────────────┐
        │ Layout Mgr │
        └──────┬─────┘
               │
             [END]
```

### 2.2 核心模块职责设计

#### A. Planner Node (规划者大脑)
不再让模型直接输出 Tool Call，而是强制要求其先输出结构化的思考和计划。
* **输入**：用户 Query + 当前 Semantic View + 上一步执行结果（如有）。
* **输出**：JSON 格式的执行计划。
* **Prompt 约束**：
  1. **Thought (思考)**：分析用户意图，识别需要修改的节点、边，以及需要更新的数据引用（检查 `inputs_refs` 和 `available_context`）。
  2. **Plan (全局计划)**：列出 1~N 个宏观步骤（如：1. 插入翻译节点; 2. 更新下游的引用路径; 3. 删除旧节点）。
  3. **Current_Step (当前步骤)**：指明本轮循环需要执行的**唯一**一个步骤。

#### B. Action Mapper Node (动作映射器)
* **职责**：接收 Planner 输出的 `Current_Step`，结合原生 Function Calling（工具绑定），精确生成对应的具体 Tool Call 及其参数。
* **优势**：将“规划”和“执行”解耦。大模型在做 FC 时只需要专注翻译当前这一小步，准确率极高。

#### C. Executor Node (执行器) & 状态快照
* **快照机制 (Checkpointing)**：在执行任何工具前，对 `AgentState` 中的 `raw_nodes` 和 `raw_edges` 进行深度拷贝（Snapshot）保存到 `state["history_snapshot"]`。
* **执行器**：调用 Python 函数修改内存状态。如果捕获到 Error（如前文设计的悬空引用错误），则将 Error 信息路由给 Reflector。

#### D. Reflector Node (反思纠错者)
* **触发条件**：Executor 执行工具返回 Error。
* **职责**：分析错误原因，并决定修复策略。
* **Prompt 设计**：*"上一步执行失败，错误信息为 [Error Msg]。请分析失败原因：是因为参数错误，还是因为遗漏了前置步骤（如未清理依赖）？请提供修正建议。"*
* **Rollback 决策**：如果检测到连续 3 次失败，Reflector 会触发状态回滚，将 `AgentState` 恢复为执行前的 Snapshot，并让 Planner 重新制定完全不同的计划。

---

## 3. 详细的工作流执行示例 (Plan -> Execute -> Reflect)

以**“删除节点 Node_A，但它被 Node_B 依赖”**这一高危操作为例，展示新架构的流转：

1. **[Planner]**:
   * **Thought**: 用户要求删除 Node_A。我需要先检查依赖，发现 Node_B 的 `inputs_refs` 中包含了 `Node_A.output`。如果直接删除会导致报错。因此我必须先修改 Node_B 的配置，再删除 Node_A。
   * **Plan**: [1. update_node_config for Node_B, 2. delete_node for Node_A]
   * **Current_Step**: 1. update_node_config for Node_B
2. **[Action Mapper]**: 生成 FC: `update_node_config(node_id="Node_B", ...)`
3. **[Executor]**: 执行成功。
4. **[Check Done]**: Plan 尚未完成 (No) -> 绕回 Planner。
5. **[Planner]**:
   * **Thought**: 步骤 1 已完成，现在可以安全删除 Node_A。
   * **Current_Step**: 2. delete_node for Node_A
6. **[Action Mapper]**: 生成 FC: `delete_node(node_id="Node_A")`
7. **[Executor]**: 执行成功。
8. **[Check Done]**: Plan 完成 (Yes) -> 进入 Layout Manager -> 结束。

**如果 Planner 最初犯了错（盲目删除）：**
1. **[Planner]**: (错误地) Current_Step: `delete_node(Node_A)`
2. **[Executor]**: 抛出 Error: *"Cannot delete... referenced by Node_B"*。
3. **[Reflector]**: 分析 Error，输出 Reflection: *"我不能直接删除 Node_A。我必须修改计划，先更新 Node_B 去除引用。"* 触发 Rollback 恢复快照。
4. **[Planner]**: 收到 Reflection，修正 Plan，回到上述正确的流转步骤。

---

## 4. 总结
通过引入 ReAct 的显式多步规划、Action Mapper 的精确映射以及 Reflector 的反思与回滚机制，Agent 的行为将从“盲人摸象的黑盒试错”转变为“深思熟虑、知错能改”的白盒专家系统，彻底满足生产环境中复杂工作流图的编排需求。