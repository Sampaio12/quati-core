# Contributing to Quati Core

Thanks for your interest! A few rules keep this project safe:

1. **Defensive only.** No offensive tooling, no credential harvesting,
   no bypasses. Security features must protect, not attack.
2. **Tests for every rule.** A new safety rule without a failing-then-
   passing test will not be merged.
3. **Fail-closed.** If a change makes the agent act without approval,
   it is a bug, not a feature.
4. **No secrets in code or tests.** Use obviously fake values
   (e.g. `bytes.fromhex("11" * 32)`) in tests.
5. **Standard library only.** No new dependencies without discussion.

## Running the tests

```bash
python -m unittest discover -s tests -v
python -m quati demo
```
