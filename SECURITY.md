# Security Policy

## Reporting a vulnerability

Please report security issues privately — do not open a public issue.
Contact the maintainer through GitHub (@Sampaio12) with a description
and, if possible, a minimal reproduction.

## Scope

Quati Core is a **defensive, local-first** agent core:

- Python standard library only; no network calls in the core.
- No credentials are stored or transmitted. The HMAC key is read only
  from the `QUATI_HMAC_KEY` environment variable.
- The executor is allowlisted and sandboxed; paths outside the
  sandbox are rejected.
- Authorisations are single-use, expiring, and human-only.

## What this is not

Quati Core is not a penetration-testing tool, not a credential
manager, and not a remote-access agent. It must never be used to act
on systems you do not own or have explicit permission to manage.
