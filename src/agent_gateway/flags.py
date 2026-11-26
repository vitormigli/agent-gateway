"""Feature flags through OpenFeature.

Application code only talks to the OpenFeature API. The *provider* decides
the values: flagd here, but swapping to LaunchDarkly, Flagsmith or Unleash
only changes `default_provider()`.
"""

from dataclasses import dataclass

from openfeature import api
from openfeature.evaluation_context import EvaluationContext
from openfeature.provider import FeatureProvider

from agent_gateway.config import settings

FLAG_MODEL = "model-rollout"  # "stable-model" | "candidate-model"
FLAG_PROMPT = "prompt-version"  # "v1" | "v2"
FLAG_FALLBACK = "fallback-enabled"  # bool


@dataclass(frozen=True)
class FlagDecision:
    model: str
    prompt_version: str
    fallback_enabled: bool


def default_provider() -> FeatureProvider:
    from openfeature.contrib.provider.flagd import FlagdProvider
    from openfeature.contrib.provider.flagd.config import ResolverType

    if settings.flagd_mode == "rpc":
        return FlagdProvider(
            host=settings.flagd_host,
            port=settings.flagd_port,
            resolver_type=ResolverType.RPC,
        )
    # Same flagd JSON, evaluated in-process and hot-reloaded on change.
    return FlagdProvider(
        resolver_type=ResolverType.FILE,
        offline_flag_source_path=settings.flags_file,
    )


def configure(provider: FeatureProvider | None = None) -> None:
    api.set_provider(provider or default_provider())


def evaluate(user_id: str, plan: str | None = None) -> FlagDecision:
    """Evaluate every flag for one user.

    `targeting_key` is what makes the rollout sticky: flagd hashes it, so the
    same user always lands in the same bucket instead of flipping between the
    old and new model from one message to the next.
    """
    client = api.get_client("agent-gateway")
    ctx = EvaluationContext(targeting_key=user_id, attributes={"plan": plan} if plan else {})
    return FlagDecision(
        model=client.get_string_value(FLAG_MODEL, "stable-model", ctx),
        prompt_version=client.get_string_value(FLAG_PROMPT, "v1", ctx),
        fallback_enabled=client.get_boolean_value(FLAG_FALLBACK, True, ctx),
    )
