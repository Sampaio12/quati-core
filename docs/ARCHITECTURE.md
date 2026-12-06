# Architecture

```
goal
  │
  ▼
┌──────────┐   propose    ┌──────────┐
│ Planner  │ ───────────▶ │  Plan    │  (steps, risk levels)
└──────────┘              └────┬─────┘
                               │ approve (human only)
                               ▼
                          ┌──────────┐
                          │  Policy  │  single-use, expiring
                          │ (authz)  │  authorisations
                          └────┬─────┘
                               │ execute (allowlist, sandbox)
                               ▼
                          ┌──────────┐
                          │ Executor │  fail-closed
                          └────┬─────┘
                               │ audit
                               ▼
                          ┌──────────┐
                          │  Audit   │  HMAC-SHA256 chain
                          │  Chain   │
                          └──────────┘
```

## Components

| Module | Responsibility |
| --- | --- |
| `quati/agent.py` | The agent loop: propose → approve → execute → audit |
| `quati/planner.py` | Goal → inspectable plan of steps with risk levels |
| `quati/policy.py` | Single-use, expiring human authorisations |
| `quati/executor.py` | Allowlisted actions inside a sandbox, fail-closed |
| `quati/audit.py` | HMAC-SHA256 chained audit log |
| `quati/memory.py` | SQLite facts + episodes; refuses to store secrets |
| `quati/cli.py` | `python -m quati demo / plan / status / audit` |

## Safety rules (non-negotiable)

1. The agent never approves its own operation.
2. Medium/high-risk steps need a human authorisation (single-use, 15 min).
3. High-risk steps additionally need explicit human confirmation.
4. Only allowlisted actions run, only inside the sandbox.
5. A broken audit chain blocks all execution.
6. No secrets are stored in memory; the HMAC key comes only from
   the `QUATI_HMAC_KEY` environment variable (64 hex chars, 32 bytes).

## Extending

- Add a goal template in `planner._TEMPLATES`.
- Add an action in `executor.ALLOWED_ACTIONS` **and** a handler in
  `Executor._dispatch` — never one without the other.
- Add tests in `tests/test_quati_core.py` for every new rule.
