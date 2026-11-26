import os
from pathlib import Path

# Tests never call a real LLM and never need the flagd container.
os.environ.setdefault("MOCK_LLM", "1")
os.environ.setdefault("FLAGD_MODE", "file")
os.environ.setdefault(
    "FLAGS_FILE", str(Path(__file__).resolve().parent.parent / "flags" / "flags.json")
)
