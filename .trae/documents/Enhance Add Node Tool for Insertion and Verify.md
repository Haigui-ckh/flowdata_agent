# Plan: Enhance Edge Handling in Tool Chain and Verify

The current implementation of `add_processing_node` merely appends a new branch (`Start -> New`) without handling existing downstream connections (leaving `Start -> End` intact). This results in a fork rather than an insertion.

I will update the tool logic to support true **Insertion**, ensuring the flow becomes `Start -> New -> End`.

## 1. Modify `src/tools.py`
Update `add_processing_node` to implement "Insert After" logic:
1.  Identify all existing edges originating from `prev_node_id`.
2.  **Relink**: Update these edges so their `source` becomes `new_node_id` (effectively moving downstream nodes to follow the new node).
3.  **Connect**: Create a new edge from `prev_node_id` to `new_node_id`.

## 2. Update `tests/test_real_execution.py`
Add specific assertions to verify topology integrity:
1.  Verify total number of edges is 2 (for a 3-node linear flow).
2.  Verify existence of edge `Start -> Process`.
3.  Verify existence of edge `Process -> End`.
4.  Verify absence of direct edge `Start -> End`.

This ensures the "Insert" command works as intuitively expected by the user.