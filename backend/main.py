import asyncio
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from graph.graph import graph
from graph.context import current_queue, emit
from graph.state import AgentState

app = FastAPI(title="Autonomous Debugging Agent — Week 2")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Keep the old REST endpoint for fallback ──────────────────────────────────

class CodeRequest(BaseModel):
    code: str
    language: str = "python"


@app.get("/")
def root():
    return {"status": "Debugging Agent v2 — multi-agent + streaming 🚀"}


@app.post("/analyze")
async def analyze_rest(request: CodeRequest):
    """Non-streaming REST endpoint (Week 1 compatibility)."""
    if not request.code.strip():
        raise HTTPException(status_code=400, detail="Code cannot be empty.")

    queue: asyncio.Queue = asyncio.Queue()
    token = current_queue.set(queue)

    initial_state: AgentState = {
        "code": request.code,
        "language": request.language,
        "ast_summary": "",
        "plan": [],
        "bugs": [],
        "explanation": "",
        "fixed_code": "",
        "verification_passed": False,
        "verification_notes": "",
        "retry_count": 0,
    }

    try:
        final_state = await graph.ainvoke(initial_state)
    finally:
        current_queue.reset(token)

    return {
        "bugs": final_state.get("bugs", []),
        "explanation": final_state.get("explanation", ""),
        "fixed_code": final_state.get("fixed_code", request.code),
        "agent_log": [],
    }


# ── WebSocket streaming endpoint ─────────────────────────────────────────────

@app.websocket("/ws/analyze")
async def websocket_analyze(websocket: WebSocket):
    """
    Streams agent reasoning token-by-token over WebSocket.

    Protocol:
      Client sends:  {"code": "...", "language": "python"}
      Server sends (multiple):
        {"type": "agent_start", "agent": "planner",  "label": "Planner"}
        {"type": "token",       "agent": "planner",  "token": "..."}
        {"type": "agent_done",  "agent": "planner",  "summary": "3-step plan"}
        {"type": "log",         "agent": "analyzer", "content": "AST: ..."}
        {"type": "result",      "bugs": [...], "fixed_code": "...", ...}
        {"type": "error",       "message": "..."}
        {"type": "done"}
    """
    await websocket.accept()

    try:
        data = await websocket.receive_json()
    except Exception:
        await websocket.close(code=1003)
        return

    code = data.get("code", "").strip()
    language = data.get("language", "python")

    if not code:
        await websocket.send_json({"type": "error", "message": "Code cannot be empty."})
        await websocket.close()
        return

    queue: asyncio.Queue = asyncio.Queue()
    token_ctx = current_queue.set(queue)

    initial_state: AgentState = {
        "code": code,
        "language": language,
        "ast_summary": "",
        "plan": [],
        "bugs": [],
        "explanation": "",
        "fixed_code": "",
        "verification_passed": False,
        "verification_notes": "",
        "retry_count": 0,
    }

    async def run_graph():
        try:
            await graph.ainvoke(initial_state)
        except Exception as exc:
            await queue.put({"type": "error", "message": str(exc)})
        finally:
            current_queue.reset(token_ctx)
            await queue.put(None)

    graph_task = asyncio.create_task(run_graph())

    try:
        while True:
            msg = await queue.get()
            if msg is None:
                break
            await websocket.send_json(msg)
        await websocket.send_json({"type": "done"})
    except WebSocketDisconnect:
        graph_task.cancel()
    except Exception as exc:
        try:
            await websocket.send_json({"type": "error", "message": str(exc)})
        except Exception:
            pass
    finally:
        if not graph_task.done():
            graph_task.cancel()
        try:
            await websocket.close()
        except Exception:
            pass