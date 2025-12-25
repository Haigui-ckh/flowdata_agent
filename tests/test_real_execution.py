import pytest
import sys
import os
import json

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agent import agent_app
from langchain_core.messages import HumanMessage
from src.state import AgentState

def test_agent_real_llm_execution():
    """
    Test the full agent loop using the REAL LLM configuration.
    This assumes a valid API key is present in src/config.py or env vars.
    """
    
    # 1. Setup Initial State (A simple Start -> End flow)
    initial_state: AgentState = {
        "raw_nodes": [
            {"id": "start", "type": "input", "data": {"label": "Start"}, "position": {"x": 0, "y": 0}},
            {"id": "end", "type": "output", "data": {"label": "End"}, "position": {"x": 200, "y": 0}}
        ],
        "raw_edges": [
            {"id": "e1", "source": "start", "target": "end"}
        ],
        # A complex query that requires understanding structure
        # Passing as dict instead of HumanMessage to avoid serialization issues
        "messages": [{"role": "user", "content": "Insert a 'process' node between start and end. Also set its temperature to 0.7."}],
        "user_query": "Insert a 'process' node between start and end. Also set its temperature to 0.7.",
        "layout_needed": False,
        "semantic_view": ""
    }
    
    print("\n--- Starting Real Agent Test ---")
    print(f"User Query: {initial_state['user_query']}")
    
    try:
        # 2. Invoke Agent
        final_state = agent_app.invoke(initial_state)
        
        print("\n--- Execution Completed ---")
        
        # 3. Analyze Results
        nodes = final_state["raw_nodes"]
        edges = final_state["raw_edges"]
        
        print(f"Final Node Count: {len(nodes)}")
        print(f"Final Edge Count: {len(edges)}")
        
        # Check if a new node was added (should be 3 nodes now)
        # Expected: start -> new_node -> end (or similar structure depending on LLM choice)
        if len(nodes) >= 3:
            print("SUCCESS: New node appears to have been added.")
            
            # Print nodes to verify type and config
            for node in nodes:
                print(f"Node {node['id']}: type={node.get('type')}, data={node.get('data')}")
                
            # Check for layout flag (should be False after manager runs)
            if not final_state["layout_needed"]:
                 print("SUCCESS: Layout manager reset the dirty flag.")
            else:
                 print("WARNING: Layout needed flag is still True.")
            
            # --- Topology Verification (Insertion Logic) ---
            # We expect: Start -> Process -> End
            # Edges: (Start -> Process) and (Process -> End)
            # Edge (Start -> End) should NOT exist.
            
            # Find the new process node ID
            process_node = next((n for n in nodes if n["type"] == "process"), None)
            start_node = next((n for n in nodes if n["id"] == "start"), None)
            end_node = next((n for n in nodes if n["id"] == "end"), None)
            
            if process_node and start_node and end_node:
                # Check Start -> Process
                edge_start_process = next((e for e in edges if e["source"] == "start" and e["target"] == process_node["id"]), None)
                if edge_start_process:
                    print("SUCCESS: Edge Start -> Process exists.")
                else:
                    print("FAILURE: Edge Start -> Process MISSING.")
                
                # Check Process -> End
                edge_process_end = next((e for e in edges if e["source"] == process_node["id"] and e["target"] == "end"), None)
                if edge_process_end:
                     print("SUCCESS: Edge Process -> End exists (Relinked correctly).")
                else:
                     print("FAILURE: Edge Process -> End MISSING.")
                     
                # Check NO Start -> End
                edge_start_end = next((e for e in edges if e["source"] == "start" and e["target"] == "end"), None)
                if not edge_start_end:
                    print("SUCCESS: Direct Edge Start -> End is gone (Correctly relinked).")
                else:
                    print("FAILURE: Direct Edge Start -> End STILL EXISTS (Fork created instead of insertion).")
            else:
                print("FAILURE: Could not find all required nodes for topology verification.")
                 
        else:
            print("FAILURE: Node count did not increase as expected.")
            print("Trace of messages:")
            for msg in final_state["messages"]:
                print(f"{type(msg).__name__}: {msg.content}")

    except Exception as e:
        print(f"ERROR: Agent execution failed: {e}")

if __name__ == "__main__":
    test_agent_real_llm_execution()
