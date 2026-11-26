import json

import pytest
from fastapi.testclient import TestClient

from agent_gateway import llm
from agent_gateway.api import app


def sse_events(body: str) -> list[dict]:
    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_health_and_version(client):
    assert client.get("/health").json() == {"status": "ok"}
    r = client.get("/version")
    assert r.headers["X-App-Color"] == r.json()["color"]


def test_chat_streams_meta_tokens_done(client):
    r = client.post("/chat", json={"message": "hi"}, headers={"X-User-Id": "u1"})
    assert r.headers["content-type"].startswith("text/event-stream")
    events = sse_events(r.text)

    assert events[0]["type"] == "meta"
    assert events[-1]["type"] == "done"
    text = "".join(e["text"] for e in events if e["type"] == "token")
    assert "You said: hi" in text
    assert len([e for e in events if e["type"] == "token"]) > 1  # actually streamed


def test_chat_rejects_empty_message(client):
    assert client.post("/chat", json={"message": ""}).status_code == 422


def test_unknown_alias_falls_back_to_stable():
    import asyncio

    async def run():
        return [e async for e in llm.stream_reply("hi", "gpt-who-knows", "v1")]

    assert "stable-model" in "".join(e.get("text", "") for e in asyncio.run(run()))


async def test_candidate_failure_falls_back_to_stable_model():
    """Simulated candidate outage: the LiteLLM Router must answer from the stable model."""
    stream = llm.stream_reply("hi", "candidate-model", "v1", mock_testing_fallbacks=True)
    events = [e async for e in stream]
    done = events[-1]
    assert done["type"] == "done"
    assert llm.settings.stable_model.split("/")[-1] in (done["served_by"] or "")


async def test_without_failure_candidate_serves_itself():
    events = [e async for e in llm.stream_reply("hi", "candidate-model", "v1")]
    assert llm.settings.candidate_model.split("/")[-1] in (events[-1]["served_by"] or "")
