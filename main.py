from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any, List
import json
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage

from src.agent import agent_app

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class AgentRequest(BaseModel):
    query: str
    graph_data: Dict[str, Any]

def serialize_message(msg):
    if isinstance(msg, dict):
        return msg
    elif isinstance(msg, HumanMessage):
        return {"role": "user", "content": msg.content}
    elif isinstance(msg, AIMessage):
        tool_calls = msg.tool_calls if hasattr(msg, "tool_calls") else []
        return {"role": "assistant", "content": msg.content, "tool_calls": tool_calls}
    elif isinstance(msg, ToolMessage):
        return {"role": "tool", "content": msg.content, "tool_call_id": msg.tool_call_id}
    else:
        return {"role": "unknown", "content": str(msg)}

@app.post("/api/run_agent")
async def run_agent(request: AgentRequest):
    initial_state = {
        "messages": [HumanMessage(content=request.query)],
        "raw_nodes": request.graph_data.get("nodes", []),
        "raw_edges": request.graph_data.get("edges", []),
        "plan": [],
        "current_step": "",
        "semantic_view": "",
        "reflection": "",
        "layout_needed": False,
        "history_snapshot": "",
        "error_count": 0
    }
    
    try:
        # Run the agent
        final_state = agent_app.invoke(initial_state)
        
        # Extract messages and serialize them for the frontend
        messages = [serialize_message(msg) for msg in final_state.get("messages", [])]
        
        return {
            "status": "success",
            "plan": final_state.get("plan", []),
            "messages": messages,
            "final_data": {
                "nodes": final_state.get("raw_nodes", []),
                "edges": final_state.get("raw_edges", [])
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
