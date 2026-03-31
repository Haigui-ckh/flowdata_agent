# Changelog

All notable changes to this project are documented here.

## 2026-03-31

### Added
- ReAct architecture upgrade with explicit nodes:
  - Planner, Action Mapper, Executor, Reflector in the state machine [agent.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/agent.py).
  - Conditional routing and rollback checkpoints.
- Logging system:
  - File-based logger and per-run logs under logs/ via [logger.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/logger.py), integrated across Planner/ActionMapper/Executor/Reflector.
- Robust JSON output handling:
  - Strict JSON formatting rules in Planner prompt and a resilient cleaner/parser in [agent.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/agent.py) to handle multiline code and minor malformations.
- System prompts extracted to configuration:
  - Centralized prompt builders in [config.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/config.py) (build_planner_prompt, build_action_mapper_prompt, build_reflector_prompt).
- Real React Flow data support:
  - Sidecar Registry expansion and serializer enhancements to handle real-world visual metadata and handles in [serializer.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/serializer.py).
- Tools for systemInput paramList management in [tools.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/tools.py):
  - add_system_input_param, delete_system_input_param, update_system_input_param_type, rename_system_input_param.
- Macro tool insert_and_rewire_node to safely insert nodes between existing links in [tools.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/tools.py).
- Integration tests:
  - Real JSON test against mock/aplus_flow_data1.json [test_real_json_data.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/tests/test_real_json_data.py).
  - Reflection flow test [test_reflection.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/tests/test_reflection.py).

### Changed
- Serializer:
  - Introduced topological sort and scope-aware fields (inputs_refs, produces, available_context) to the semantic view in [serializer.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/serializer.py).
  - Expanded non-business visual metadata extraction into sidecar_registry.
- Agent state:
  - Added planning and reflection fields (plan, current_step, reflection, error_count, history_snapshot) in [state.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/state.py).
- Tools:
  - update_node_config improved to accept stringified JSON for complex values in [tools.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/tools.py).

### Fixed
- Multiline code in LLM outputs causing JSON parse failures:
  - Planner JSON parsing now resilient; tests show complex Python code updates succeed in [agent.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/agent.py).
- Dangling references on destructive operations:
  - delete_node now performs dependency checks using inputs_refs scanning before deletion in [tools.py](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/src/tools.py).

### Compatibility
- Successfully adapted to real React Flow payload structure:
  - Verified end-to-end updates using [aplus_flow_data1.json](file:///Users/kaihuicao/project/ai_practice/agent/treedata_agent/mock/aplus_flow_data1.json) with weighted calculation scenario and visual metadata separation.
