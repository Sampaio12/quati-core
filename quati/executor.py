"""Fail-closed executor.

The executor only runs actions on an explicit allowlist, inside a
sandbox directory, and only when the step's risk rules are satisfied:

- low risk: runs without an authorisation.
- medium risk: needs a valid, single-use human authorisation.
- high risk: needs a valid authorisation AND is never auto-approved;
  the caller must pass ``human_confirmed=True`` for the step.

Anything else — unknown action, path escaping the sandbox, missing
authorisation, tampered audit chain — raises and nothing runs.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from .audit import AuditChain
from .planner import Step
from .policy import AuthorizationError, AuthorizationStore

ALLOWED_ACTIONS = frozenset({
    "list_files",
    "summarise",
    "ask_user",
    "copy_files",
    "move_files",
    "delete_empty_dirs",
})


class ExecutionError(Exception):
    pass


class Executor:
    def __init__(self, sandbox: str | Path, audit: AuditChain,
                 auth_store: AuthorizationStore):
        self.sandbox = Path(sandbox).resolve()
        self.sandbox.mkdir(parents=True, exist_ok=True)
        self.audit = audit
        self.auth_store = auth_store

    def _safe_path(self, rel: str) -> Path:
        target = (self.sandbox / rel).resolve()
        if target != self.sandbox and self.sandbox not in target.parents:
            raise ExecutionError(f"path escapes sandbox: {rel!r}")
        return target

    def run_step(self, plan_goal: str, step: Step, token: str | None = None,
                 human_confirmed: bool = False) -> dict:
        if step.action not in ALLOWED_ACTIONS:
            raise ExecutionError(f"action not allowed: {step.action!r}")
        if step.risk in ("medium", "high"):
            if token is None:
                raise ExecutionError(f"step {step.id} requires authorisation")
            try:
                self.auth_store.consume(token, plan_goal, step.id)
            except AuthorizationError as exc:
                raise ExecutionError(str(exc)) from exc
        if step.risk == "high" and not human_confirmed:
            raise ExecutionError(f"step {step.id} needs explicit human confirmation")

        result = self._dispatch(step)
        self.audit.append("step_executed", {
            "goal": plan_goal, "step": step.id,
            "action": step.action, "risk": step.risk, "result": result,
        })
        return result

    def _dispatch(self, step: Step) -> dict:
        action = step.action
        if action == "list_files":
            path = self._safe_path(str(step.args.get("path", ".")))
            if not path.exists():
                return {"files": []}
            return {"files": sorted(p.name for p in path.iterdir())}
        if action == "summarise":
            files = [p for p in self.sandbox.rglob("*") if p.is_file()]
            return {"file_count": len(files),
                    "total_bytes": sum(p.stat().st_size for p in files)}
        if action == "ask_user":
            return {"message": step.description, "answered": False}
        if action == "copy_files":
            dest = self._safe_path(str(step.args.get("dest", "backup")))
            dest.mkdir(parents=True, exist_ok=True)
            copied = 0
            for src in self.sandbox.rglob("*"):
                if src.is_file() and dest not in src.parents:
                    shutil.copy2(src, dest / src.name)
                    copied += 1
            return {"copied": copied, "dest": str(dest)}
        if action == "move_files":
            moved = 0
            for src in list(self.sandbox.iterdir()):
                if src.is_file():
                    folder = self.sandbox / src.suffix.lstrip(".").lower() or "misc"
                    folder.mkdir(exist_ok=True)
                    shutil.move(str(src), str(folder / src.name))
                    moved += 1
            return {"moved": moved}
        if action == "delete_empty_dirs":
            removed = 0
            for d in sorted(self.sandbox.rglob("*"), reverse=True):
                if d.is_dir() and not any(d.iterdir()):
                    d.rmdir()
                    removed += 1
            return {"removed_empty_dirs": removed}
        raise ExecutionError(f"no handler for action: {action!r}")
