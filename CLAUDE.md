# Project instructions for Claude

This project follows the rules of the portfolio master plan:

1. No client code or data — the gateway serves a generic assistant prompt and
   synthetic users (`user-0` … `user-19999`).
2. No committed secrets — `.env` is gitignored; `.env.example` lists the keys.
   `gitleaks` runs on pre-commit and in CI.
3. Every project reports numeric evaluation metrics — see `evals/results.md`.
4. Everything runs with a single command: `docker compose up` or `make test`
   — the LLM is mocked by default (`MOCK_LLM=1`), no API key needed.
5. README in English, with a short "Resumo em português" section at the end.
   Header banner + badges matching the other portfolio repos.
6. Small, descriptive commits using Conventional Commits.
7. Prefer simplicity — LiteLLM's Router instead of a custom proxy, nginx
   `split_clients` + a bash script instead of a service mesh.

## Layout

- `src/agent_gateway/llm.py` — LiteLLM Router with two logical aliases
  (`stable-model`, `candidate-model`) and candidate → stable fallback.
- `src/agent_gateway/flags.py` — OpenFeature client; flagd provider in `file`
  mode (in-process, dev/tests/CI) or `rpc` mode (flagd container).
- `src/agent_gateway/api.py` — FastAPI: `/chat` (SSE), `/health`, `/version`.
- `flags/flags.json` — flag definitions. Use the **shorthand** `fractional`
  form (no explicit bucket key): an explicit `{"var": "targetingKey"}` makes
  every flag bucket users identically and confounds experiments (see ADR 0002).
- `deploy/nginx/` + `scripts/deploy.sh` — blue/green + canary. `split.conf`
  is generated; local deploy state lives in `.deploy-state` (gitignored).
- `evals/run_eval.py` (offline) and `evals/canary_eval.py` (needs a running
  stack) — `make eval` merges both into `evals/results.md`.
- Never run with `MOCK_LLM=0` in tests or CI — that spends real API money.
