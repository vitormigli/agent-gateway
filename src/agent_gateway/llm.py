"""LLM layer on top of the LiteLLM Router.

One Router exposes *logical aliases* ("stable-model", "candidate-model"). The
rest of the code never says "claude" or "gemini": changing provider is an
environment variable, and a failing candidate falls back to the stable model.
"""

from collections.abc import AsyncIterator

from litellm import Router

from agent_gateway.config import settings

PROMPTS = {
    "v1": "You are a helpful assistant. Answer briefly, in the user's language.",
    "v2": (
        "You are a helpful, direct assistant. Answer in the user's language. "
        "Lead with the answer and use at most 3 sentences."
    ),
}

ALIASES = ("stable-model", "candidate-model")


def build_router() -> Router:
    return Router(
        model_list=[
            {"model_name": "stable-model", "litellm_params": {"model": settings.stable_model}},
            {
                "model_name": "candidate-model",
                "litellm_params": {"model": settings.candidate_model},
            },
        ],
        # Candidate errors, times out or gets rate-limited -> retry on the stable model.
        fallbacks=[{"candidate-model": ["stable-model"]}],
        num_retries=1,
        timeout=60,
    )


router = build_router()


async def stream_reply(
    message: str,
    model: str,
    prompt_version: str,
    fallback_enabled: bool = True,
    **extra,
) -> AsyncIterator[dict]:
    """Yield {"type": "token", "text": ...} events, then {"type": "done", ...}."""
    if model not in ALIASES:
        model = "stable-model"

    kwargs: dict = dict(extra)
    if settings.mock_llm:
        kwargs.setdefault("mock_response", f"[mock:{model}:{prompt_version}] You said: {message}")
    if not fallback_enabled:
        # Per-request opt-out: measure the candidate model on its own.
        kwargs["fallbacks"] = []

    response = await router.acompletion(
        model=model,
        messages=[
            {"role": "system", "content": PROMPTS.get(prompt_version, PROMPTS["v1"])},
            {"role": "user", "content": message},
        ],
        stream=True,
        **kwargs,
    )

    served_by = None
    async for chunk in response:
        served_by = served_by or getattr(chunk, "model", None)
        text = chunk.choices[0].delta.content if chunk.choices else None
        if text:
            yield {"type": "token", "text": text}

    yield {"type": "done", "served_by": served_by}
