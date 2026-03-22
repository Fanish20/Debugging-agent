import asyncio
import contextvars

# Set once per WebSocket connection before graph.ainvoke()
# Nodes call emit() without needing to know about WebSocket
current_queue: contextvars.ContextVar[asyncio.Queue] = contextvars.ContextVar("current_queue")


async def emit(msg: dict):
    """Put a message on the active WebSocket queue. Safe to call from any node."""
    try:
        q = current_queue.get()
        await q.put(msg)
    except LookupError:
        pass  # No active WebSocket (e.g. during testing), silently drop