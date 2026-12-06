# Quati Core 🦡

> **A local autonomous agent core — memory, planning, human authorization, HMAC audit, fail-closed execution.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-passing-brightgreen)]()

**Created by Marcelo Sampaio ([@Sampaio12](https://github.com/Sampaio12))**

Quati Core is the heart of an autonomous agent that runs **entirely on your machine**: it remembers facts, turns goals into inspectable plans, and executes them — but only with a human's approval, only inside a sandbox, and with every step recorded in a cryptographic audit chain.

The core idea, in one line: **the AI proposes, a human approves, everything is audited.**

## Why Quati Core is different

- **Local-first, offline by default** — Python standard library only. No cloud, no API key, nothing leaves your machine.
- **Fail-closed** — if authorization, policy or audit verification fails, nothing executes.
- **No self-approval** — the agent can never approve its own operation or grant itself a permission.
- **Auditable** — every event is chained with HMAC-SHA256. Tampering breaks the chain and blocks execution.
- **Memory that respects secrets** — facts and episodes live in SQLite; anything that looks like a credential is refused on write.

## Quick start

```bash
git clone https://github.com/Sampaio12/quati-core.git
cd quati-core
python -m unittest discover -s tests -v

# Guided demo (safe, local only, uses a temp directory)
python -m quati demo

# Plan a goal
python -m quati plan "check workspace"

# Remember a fact (never a secret)
python -m quati remember owner "Marcelo Sampaio"
python -m quati recall owner
```

## How it works

```
goal → Planner (plan + risk levels)
     → Policy (single-use, expiring human authorization)
     → Executor (allowlisted actions, sandboxed, fail-closed)
     → Audit (HMAC-SHA256 chain)
```

| Module | Responsibility |
| --- | --- |
| `quati/agent.py` | The agent loop: propose → approve → execute → audit |
| `quati/planner.py` | Goal → inspectable plan of steps with risk levels |
| `quati/policy.py` | Single-use, expiring human authorizations |
| `quati/executor.py` | Allowlisted actions inside a sandbox, fail-closed |
| `quati/audit.py` | HMAC-SHA256 chained audit log |
| `quati/memory.py` | SQLite facts + episodes; refuses to store secrets |
| `quati/cli.py` | `python -m quati demo / plan / status / audit` |

## Safety rules

1. Low-risk steps run freely; medium-risk steps need a human authorization.
2. High-risk steps need an authorization **and** explicit human confirmation.
3. Authorizations are single-use and expire after 15 minutes.
4. Only allowlisted actions run, only inside the sandbox.
5. A broken audit chain blocks all execution.
6. The HMAC key comes only from the `QUATI_HMAC_KEY` environment variable (64 hex chars, 32 bytes) — never from the repo.

```bash
# Enable signed audit records
export QUATI_HMAC_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
python -m quati demo
```

## Examples

- `examples/demo.py` — minimal end-to-end run in a temp directory.
- `docs/ARCHITECTURE.md` — diagrams, components and how to extend it.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Related projects

- [ARES](https://github.com/Sampaio12/ares) — Autonomous Risk & Enterprise Security, built on the same principles.
- [nox-shield](https://github.com/Sampaio12/nox-shield) — defensive Python code auditor.
- [jailbreak-guard](https://github.com/Sampaio12/jailbreak-guard) — jailbreak / prompt-injection detector.

## License

MIT — see [LICENSE](LICENSE).
