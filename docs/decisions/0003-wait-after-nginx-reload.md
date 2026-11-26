# 3. Wait after an nginx reload before reporting a traffic switch as done

## Status

Accepted

## Context

`deploy.sh` switches traffic by rewriting `split.conf` and running
`nginx -s reload`. The reload command returns immediately, but the reload is
graceful: old worker processes keep serving their in-flight requests and, for
a short window, keep accepting new ones with the old configuration.

Measured with `evals/canary_eval.py`: right after `promote` with no wait,
**90 of the first 100 requests** still landed on the old color. In the first
version of the script this showed up as a "promote" that looked broken when
traffic was checked immediately afterwards.

## Decision

`reload_nginx` sleeps `RELOAD_WAIT` seconds (default 2) after the reload,
so `canary`, `promote` and `rollback` only return once the switch is
effective. We keep the graceful reload rather than restarting nginx, because a
restart would cut open SSE streams mid-answer.

## Consequences

- With the 2 s wait, 0/100 requests hit the old color after a promote.
- Every traffic switch costs ~2 s of script time, which is irrelevant next to
  how long a canary step is observed in practice.
- Long-lived SSE streams on the old color finish naturally — another reason
  the old color stays running after a promote, instead of being stopped.
