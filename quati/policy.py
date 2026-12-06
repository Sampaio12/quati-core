"""Human authorisation: single-use, expiring, explicit approvals.

Rules enforced here (and nowhere else):
- An authorisation is created for ONE plan, ONE step, and expires.
- It can be consumed exactly once; a second use is denied.
- The agent can never approve its own operation: the approver must
  be a human (``approver="human"``); anything else is rejected.
- Expired or unknown authorisations deny execution (fail-closed).
"""

from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field

DEFAULT_TTL_SECONDS = 900  # 15 minutes


@dataclass
class Authorization:
    token: str
    plan_goal: str
    step_id: str
    approver: str
    expires_at: float
    consumed: bool = False

    def is_valid(self, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        return (not self.consumed) and now < self.expires_at


class AuthorizationError(Exception):
    pass


class AuthorizationStore:
    def __init__(self) -> None:
        self._store: dict[str, Authorization] = {}

    def request(self, plan_goal: str, step_id: str, approver: str = "human",
                ttl_seconds: int = DEFAULT_TTL_SECONDS) -> Authorization:
        if approver != "human":
            raise AuthorizationError("only a human can approve an operation")
        if ttl_seconds <= 0:
            raise AuthorizationError("ttl must be positive")
        auth = Authorization(
            token=secrets.token_hex(16),
            plan_goal=plan_goal,
            step_id=step_id,
            approver=approver,
            expires_at=time.time() + ttl_seconds,
        )
        self._store[auth.token] = auth
        return auth

    def consume(self, token: str, plan_goal: str, step_id: str) -> Authorization:
        """Validate and single-use-consume an authorisation, or raise."""
        auth = self._store.get(token)
        if auth is None:
            raise AuthorizationError("unknown authorisation token")
        if auth.plan_goal != plan_goal or auth.step_id != step_id:
            raise AuthorizationError("authorisation does not match this step")
        if not auth.is_valid():
            raise AuthorizationError("authorisation expired or already used")
        auth.consumed = True
        return auth

    def pending(self) -> list[Authorization]:
        now = time.time()
        return [a for a in self._store.values() if a.is_valid(now)]
