"""HTTP API.

POST /chat    -> streamed reply (Server-Sent Events: meta, token..., done)
GET  /health  -> liveness, used by Docker healthchecks
GET  /version -> which color (blue/green) and version served the request
"""

import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from agent_gateway import flags
from agent_gateway.config import settings
from agent_gateway.llm import stream_reply


@asynccontextmanager
async def lifespan(_: FastAPI):
    flags.configure()
    yield


app = FastAPI(title="agent-gateway", version=settings.app_version, lifespan=lifespan)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    plan: str | None = None


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@app.middleware("http")
async def tag_instance(request, call_next):
    response = await call_next(request)
    response.headers["X-App-Color"] = settings.app_color
    response.headers["X-App-Version"] = settings.app_version
    return response


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/version")
async def version():
    return {"version": settings.app_version, "color": settings.app_color}


@app.post("/chat")
async def chat(body: ChatIn, x_user_id: str = Header(default="anonymous")):
    decision = flags.evaluate(x_user_id, body.plan)

    async def events():
        # First event tells the client which variant this user got.
        yield _sse(
            {
                "type": "meta",
                "model": decision.model,
                "prompt_version": decision.prompt_version,
                "fallback_enabled": decision.fallback_enabled,
                "color": settings.app_color,
                "version": settings.app_version,
            }
        )
        try:
            async for event in stream_reply(
                body.message,
                decision.model,
                decision.prompt_version,
                decision.fallback_enabled,
            ):
                yield _sse(event)
        except Exception as exc:  # an upstream failure becomes an event, not a dropped stream
            yield _sse({"type": "error", "detail": type(exc).__name__})

    return StreamingResponse(events(), media_type="text/event-stream")
