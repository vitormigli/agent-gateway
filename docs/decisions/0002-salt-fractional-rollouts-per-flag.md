# 2. Salt fractional rollouts per flag (use flagd's shorthand form)

## Status

Accepted

## Context

The first version of `flags/flags.json` used the explicit form of flagd's
`fractional` operator on both experiments:

```json
"fractional": [{ "var": "targetingKey" }, ["stable", 90], ["candidate", 10]]
```

The test checking that both prompt versions appear inside the candidate
bucket failed: **394 of 394** candidate-model users also got prompt `v2`.
Reading the provider's source (`openfeature.contrib.tools.flagd.core
.targeting.custom_ops._resolve_bucket_by`) showed why: with an explicit
bucket key, flagd hashes exactly that value — the user id — so every flag
puts a given user at the same point of the hash range. The top 10% of users
(candidate) were always inside the top 50% (prompt v2). Two experiments meant
to be independent were perfectly confounded: any quality change would have
been impossible to attribute to the model or to the prompt.

## Decision

Use the shorthand form with no bucket key:

```json
"fractional": [["stable", 90], ["candidate", 10]]
```

In shorthand, flagd hashes `[flagKey, targetingKey]`, so each flag gets its
own independent split while each one stays sticky per user.

## Consequences

- Prompt `v2` share inside the candidate bucket went from 100% to ~50%
  (`evals/results.md`), and `test_rollouts_are_independent_across_flags`
  guards against regressing.
- If two flags must deliberately move together (e.g. a model and the prompt
  tuned for it), that should be one flag with combined variants, not two flags
  sharing a hash.
