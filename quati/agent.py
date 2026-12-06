"""Quati — the agent itself.

The loop is deliberately boring and safe:

    propose  -> plan_for(goal)
    approve  -> human authorises medium/high-risk steps
    execute  -> executor runs only authorised, allowlisted steps
    audit    -> every decision is written to the HMAC audit chain

The agent never approves its own work, never runs an unlisted action,
and stops (fail-closed) the moment authorisation, policy or audit
verification fails.
"""

from __future__ import annotations

from pathlib import Path

from .audit import AuditChain
from .executor import Executor
from .memory import Memory
from .planner import Plan, plan_for
from .policy import AuthorizationStore


class Quati:
    def __init__(self, sandbox: str | Path = "sandbox",
                 memory_path: str | Path = ":memory:"):
        self.audit = AuditChain()
        self.auth_store = AuthorizationStore()
        self.memory = Memory(memory_path)
        self.executor = Executor(sandbox, self.audit, self.auth_store)

    def propose(self, goal: str) -> Plan:
        plan = plan_for(goal)
        self.audit.append("plan_proposed", plan.to_dict())
        self.memory.log_episode("plan", f"Proposed plan for goal: {goal}",
                                {"steps": len(plan.steps)})
        return plan

    def request_approval(self, plan: Plan, step_id: str):
        step = next((s for s in plan.steps if s.id == step_id), None)
        if step is None:
            raise ValueError(f"unknown step: {step_id}")
        auth = self.auth_store.request(plan.goal, step_id)
        self.audit.append("approval_requested",
                          {"goal": plan.goal, "step": step_id})
        return auth

    def run(self, plan: Plan, approvals: dict[str, str] | None = None,
            confirm_high: set[str] | None = None) -> list[dict]:
        """Execute a plan. ``approvals`` maps step id -> authorisation token."""
        approvals = approvals or {}
        confirm_high = confirm_high or set()
        ok, problems = self.audit.verify()
        if not ok:
            raise RuntimeError(f"audit chain broken, refusing to run: {problems}")
        results = []
        for step in plan.steps:
            result = self.executor.run_step(
                plan.goal, step,
                token=approvals.get(step.id),
                human_confirmed=step.id in confirm_high,
            )
            results.append({"step": step.id, "action": step.action, "result": result})
            self.memory.log_episode("executed", step.description,
                                    {"step": step.id, "action": step.action})
        self.audit.append("plan_completed",
                          {"goal": plan.goal, "steps": len(results)})
        return results

    def status(self) -> dict:
        ok, problems = self.audit.verify()
        return {
            "audit_ok": ok,
            "audit_problems": problems,
            "audit_events": len(self.audit.records),
            "audit_signed": all(r.signed for r in self.audit.records),
            "pending_approvals": len(self.auth_store.pending()),
            "facts": len(self.memory.all_facts()),
        }
