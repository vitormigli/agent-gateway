# 1. Two rollout layers: nginx canary for code, feature flags for behavior

## Status

Accepted

## Context

An LLM product changes in two very different ways. Some changes are *code*:
a new version of the service, an upgraded dependency, a new endpoint. Others
are *behavior* with the same code: a different model behind an alias, a new
system prompt, fallback on or off. Both need gradual exposure and fast undo,
but at very different speeds — a prompt change should take seconds, a code
change has to build and boot a container.

## Decision

- **Code** goes through infrastructure canary: two identical environments
  (blue/green) behind nginx, with `split_clients` sending a percentage of
  users to the idle color (`scripts/deploy.sh release / canary / promote /
  rollback`).
- **Behavior** goes through OpenFeature flags evaluated per request
  (`model-rollout`, `prompt-version`, `fallback-enabled`), served by flagd
  from `flags/flags.json`, which flagd hot-reloads without a deploy.

Both layers key on the user id so a user's experience is consistent.

## Consequences

- Swapping a model or prompt for 10% of users is a one-line JSON edit, no
  container rebuild.
- A bad release is undone by `rollback` in ~2 s while the old color is still
  running — no rebuild, no redeploy.
- Two places can change what a user sees, so the `/chat` stream's first
  `meta` event reports both: color/version (infra) and model/prompt (flags).
