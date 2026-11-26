<div align="center">

<img src="https://capsule-render.vercel.app/api?type=rect&color=0:1a120b,100:b8860b&height=110&section=header&text=agent-gateway&fontSize=34&fontColor=ffffff&fontAlignY=55" width="100%"/>

[![CI](https://github.com/vitormigli/agent-gateway/actions/workflows/ci.yml/badge.svg)](https://github.com/vitormigli/agent-gateway/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11+-3776AB?logo=python&logoColor=white)
![LiteLLM](https://img.shields.io/badge/LiteLLM-router_%2B_fallback-b8860b)
![OpenFeature](https://img.shields.io/badge/OpenFeature-flagd-7c3aed)

</div>

An LLM agent gateway built for teams that swap models and prompts every week:
put the new model or prompt in front of 10% of users, compare, then promote or
roll back without downtime. It covers two kinds of rollout. **Behavior**
changes (model, prompt, fallback) go through **OpenFeature** flags. **Code**
changes go through **blue/green + canary** deploys behind nginx. Every model
call runs through a **LiteLLM** Router that falls back from the candidate model
to the stable one.

## Demo

```bash
docker compose up
```

Starts flagd, a blue and a green copy of the gateway, and nginx on `:8080`, with
the LLM mocked (no API key, no cost). Then:

```bash
curl -N -X POST localhost:8080/chat -H 'Content-Type: application/json' \
  -H 'X-User-Id: alice' -d '{"message": "hi"}'

./scripts/deploy.sh release v2    # build v2 into the idle color, 0% traffic
./scripts/deploy.sh canary 10      # 10% of users -> v2 (sticky per user)
./scripts/traffic.sh 200           # count which version each simulated user hit
./scripts/deploy.sh promote        # blue/green flip: 100% -> v2, v1 kept for rollback
./scripts/deploy.sh rollback
```

Or locally, without Docker:

```bash
uv sync
make test    # 11 tests, mocked LLM, offline
make run     # gateway on :8000
make eval    # this project's own eval: see Results below
```

## Architecture

```mermaid
flowchart LR
    U[User + X-User-Id] --> N[nginx split_clients<br/>canary % per user]
    N -->|active color| B[app-blue v1]
    N -->|canary %| G[app-green v2]
    B & G --> F{OpenFeature<br/>flagd}
    F -->|model-rollout 90/10<br/>prompt-version 50/50| R[LiteLLM Router]
    R --> S[stable-model<br/>Claude]
    R --> C[candidate-model<br/>Gemini]
    C -. error / timeout / 429 .-> S
    R --> SSE[SSE stream: meta, token..., done]
```

The first event of every `/chat` stream reports what the user actually got
(color, version, model alias, prompt version), so each response can be
attributed to the variant that produced it.

## Results

Full breakdown in [`evals/results.md`](evals/results.md).

| Metric | Value |
|---|---|
| Flag rollout, configured vs observed (20k users) | 10% vs 9.76% |
| Sticky assignment (same user, same variant) | 100% |
| Prompt v2 share inside the candidate bucket | 51.6% (was **100%**, see below) |
| Candidate outages answered by the stable model | 200/200, 0 dropped |
| nginx canary 10% / 50%, observed (2k users per step) | 10.1% / 49.9% |
| Requests on the old color right after promote | 0/100 (was **90/100**, see below) |
| Gateway overhead, time to first token p50 (mocked model) | 4.3 ms |

**Real bugs found while building it, not staged:**

- **Two experiments were silently confounded.** The first `flags.json` used
  flagd's explicit `fractional` form, `[{"var": "targetingKey"}, ...]`, for both
  the model rollout and the prompt A/B test. A test that only checked "both
  prompt versions appear among candidate-model users" failed: **394 of 394**
  candidate users also got prompt v2. Reading the provider source explained it:
  with an explicit key, flagd hashes only the user id, so every flag cuts the
  hash range at the same place, and the top 10% always sits inside the top 50%.
  Any quality change would have been impossible to attribute to the model or
  to the prompt. The fix was the shorthand form, which hashes
  `[flagKey, userId]`. There is now a regression test for it.
  [ADR 0002](docs/decisions/0002-salt-fractional-rollouts-per-flag.md).
- **"Promote" looked broken.** Right after `nginx -s reload`, the old workers
  keep accepting connections for a moment. Measured: **90 of the first 100
  requests** after a promote still went to the old version. The script now
  waits for the switch to settle (0/100 stale) instead of restarting nginx,
  which would cut open SSE streams mid-answer.
  [ADR 0003](docs/decisions/0003-wait-after-nginx-reload.md).
- A smaller one: at 4,000 sequential user ids the 10% rollout read as 7.5% and
  the 50/50 prompt split as 56/44. That was sampling noise, not hash bias: at
  20,000 ids (sequential or UUIDs) both land within 0.7 pp. The tests and the
  eval use 20k for that reason.

## Technical decisions and trade-offs

- **Two rollout layers.** Behavior changes go through flags, which take
  seconds and need no rebuild. Code changes go through blue/green + canary,
  which need a container rebuild but come with instant rollback. Both are keyed
  by user id.
  [ADR 0001](docs/decisions/0001-two-rollout-layers.md).
- **Logical model aliases in LiteLLM** (`stable-model`, `candidate-model`).
  The code never names a provider, so swapping Gemini for GPT or a local model
  is an env var. Fallback is declared once in the Router, not wrapped around
  every call.
- **nginx `split_clients` + a bash script** instead of Kubernetes, Argo
  Rollouts or a service mesh. Same mechanics (weighted split, sticky key,
  promote/rollback), small enough to read in one sitting. The same ideas map
  onto Argo Rollouts / Flagger.
- **OpenFeature, not a vendor SDK.** The app only calls the OpenFeature API.
  flagd could be replaced by LaunchDarkly, Flagsmith or Unleash by changing one
  function (`default_provider()`), and a test proves it with an in-memory
  provider.

## How to run

```bash
cp .env.example .env    # only needed with MOCK_LLM=0 (real, billed API calls)
uv sync
make test               # unit + API tests, mocked LLM
make eval               # offline eval, writes evals/results.md
make up                 # docker compose stack via scripts/deploy.sh
make release V=v2 && make canary PCT=10 && make promote   # full rollout
make eval-canary        # measure real nginx routing against the running stack
make lint
```

Flags live in [`flags/flags.json`](flags/flags.json), and flagd hot-reloads
them. Moving the model rollout from 10% to 25% is a one-line edit with no deploy.

## Limitations and next steps

- **No automatic canary analysis.** Promotion is manual. Next step: read error
  rate and latency per color (Prometheus) and promote or roll back
  automatically, as Argo Rollouts / Flagger do.
- **Quality isn't measured per variant yet.** The `meta` event makes every
  response attributable, but nothing scores the responses. Pairing this with
  [promptcheck](https://github.com/vitormigli/promptcheck) or
  [sales-agent-evals](https://github.com/vitormigli/sales-agent-evals) would
  close the loop.
- **The nginx numbers in `evals/results.md` came from a local nginx plus two
  uvicorn instances**, because container registries weren't reachable where it
  was built. CI runs the same eval against the real `docker compose` stack on
  every push. There, canary 10% / 50% measured 9.0% / 50.0% (500 users), and
  the no-wait promote left **25/100** requests on the old color (vs 90/100
  locally). The effect is real in both setups, its size depends on timing, and
  the 2 s wait brought it to 0/100 in both.
- **Generative UI** (e.g. A2UI-style component events in the same SSE stream,
  rendered by a Next.js client) is the natural next feature for the streaming
  endpoint.

## Resumo em português

Gateway de agente de IA para times que trocam de modelo e de prompt toda
semana: coloca a versão nova para 10% dos usuários, compara, e promove ou volta
atrás sem derrubar nada. Mudanças de comportamento (modelo, prompt, fallback)
passam por feature flags com **OpenFeature + flagd**. Mudanças de código passam
por deploy **blue/green + canary** com nginx. Toda chamada de LLM passa pelo
**LiteLLM**, que cai do modelo novo para o estável se o novo falhar. Achou dois
bugs reais durante o desenvolvimento. O primeiro: os dois experimentos (modelo
e prompt) estavam confundidos, e 100% dos usuários do modelo novo recebiam
também o prompt v2, porque o flagd usava o mesmo hash para as duas flags. O
segundo: logo depois de um "promote", 90 de 100 requests ainda iam para a versão
antiga por causa do reload gradual do nginx. Os dois foram corrigidos e
medidos, e ganharam teste de regressão e ADR.
