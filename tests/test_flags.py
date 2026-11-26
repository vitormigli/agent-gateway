from collections import Counter

import pytest
from openfeature.provider.in_memory_provider import InMemoryFlag, InMemoryProvider

from agent_gateway import flags


@pytest.fixture(scope="module", autouse=True)
def file_provider():
    """Evaluate the real flags/flags.json in-process (same rules flagd uses)."""
    flags.configure()
    yield


def test_rollout_matches_configured_percentage():
    n = 20_000  # small samples of sequential ids drift a few points; 20k is within ~0.5pp
    counts = Counter(flags.evaluate(f"user-{i}").model for i in range(n))
    share = counts["candidate-model"] / n
    assert 0.09 < share < 0.11, counts  # configured at 10%


def test_rollout_is_sticky_per_user():
    for i in range(50):
        uid = f"user-{i}"
        assert len({flags.evaluate(uid).model for _ in range(5)}) == 1


def test_beta_plan_always_gets_candidate():
    assert all(flags.evaluate(f"u{i}", plan="beta").model == "candidate-model" for i in range(30))


def test_rollouts_are_independent_across_flags():
    """Regression test for a real bug: with an explicit {"var": "targetingKey"} bucket key,
    flagd hashed only the user id, so every candidate-model user also got prompt v2 and the
    two experiments were confounded. The shorthand form salts the hash with the flag key."""
    decisions = [flags.evaluate(f"user-{i}") for i in range(20_000)]
    candidate = [d for d in decisions if d.model == "candidate-model"]
    v2_share = sum(d.prompt_version == "v2" for d in candidate) / len(candidate)
    assert 0.4 < v2_share < 0.6, v2_share  # ~50/50 inside the candidate bucket too


def test_provider_is_swappable_without_touching_app_code():
    flags.configure(
        InMemoryProvider(
            {
                flags.FLAG_MODEL: InMemoryFlag("c", {"c": "candidate-model"}),
                flags.FLAG_PROMPT: InMemoryFlag("v2", {"v2": "v2"}),
                flags.FLAG_FALLBACK: InMemoryFlag("off", {"off": False}),
            }
        )
    )
    try:
        assert flags.evaluate("anyone") == flags.FlagDecision("candidate-model", "v2", False)
    finally:
        flags.configure()
