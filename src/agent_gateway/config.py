"""Settings read from environment variables (12-factor)."""

import os
from dataclasses import dataclass, field


def _env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes"}


@dataclass(frozen=True)
class Settings:
    # Identity of this instance: proves which color/version served a request.
    app_version: str = field(default_factory=lambda: os.getenv("APP_VERSION", "dev"))
    app_color: str = field(default_factory=lambda: os.getenv("APP_COLOR", "local"))

    # Real models behind each logical LiteLLM alias.
    stable_model: str = field(
        default_factory=lambda: os.getenv("STABLE_MODEL", "anthropic/claude-sonnet-5")
    )
    candidate_model: str = field(
        default_factory=lambda: os.getenv("CANDIDATE_MODEL", "gemini/gemini-2.5-flash")
    )

    # MOCK_LLM=1: LiteLLM returns a fake streamed response, no API key, no cost.
    mock_llm: bool = field(default_factory=lambda: _env_bool("MOCK_LLM"))

    # Feature flags: "file" evaluates flags/flags.json in-process (dev, tests, CI);
    # "rpc" talks to the flagd container (docker compose).
    flagd_mode: str = field(default_factory=lambda: os.getenv("FLAGD_MODE", "file"))
    flagd_host: str = field(default_factory=lambda: os.getenv("FLAGD_HOST", "localhost"))
    flagd_port: int = field(default_factory=lambda: int(os.getenv("FLAGD_PORT", "8013")))
    flags_file: str = field(default_factory=lambda: os.getenv("FLAGS_FILE", "flags/flags.json"))


settings = Settings()
