"""Planner: turn a goal into a small, inspectable plan of steps.

A plan is a list of steps. Each step has:
- an id, a human-readable description
- an action (must be in the executor's allowlist to ever run)
- a risk level: "low" (safe to run), "medium" (needs approval),
  "high" (needs approval and is never auto-approved)
- optional arguments

The planner never executes anything. It only proposes.
"""

from __future__ import annotations

from dataclasses import dataclass, field

RISK_LEVELS = ("low", "medium", "high")


@dataclass
class Step:
    id: str
    description: str
    action: str
    risk: str = "low"
    args: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.risk not in RISK_LEVELS:
            raise ValueError(f"unknown risk level: {self.risk!r}")
        if not self.action:
            raise ValueError("step action must not be empty")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "description": self.description,
            "action": self.action,
            "risk": self.risk,
            "args": self.args,
        }


@dataclass
class Plan:
    goal: str
    steps: list[Step] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"goal": self.goal, "steps": [s.to_dict() for s in self.steps]}

    def needs_approval(self) -> bool:
        return any(s.risk in ("medium", "high") for s in self.steps)

    def high_risk_steps(self) -> list[Step]:
        return [s for s in self.steps if s.risk == "high"]


# A tiny built-in catalogue of goal -> plan templates. Real deployments
# plug in their own planner; this keeps the core honest and testable.
_TEMPLATES: dict[str, list[dict]] = {
    "check workspace": [
        {"id": "s1", "description": "List files in the workspace",
         "action": "list_files", "risk": "low", "args": {"path": "."}},
        {"id": "s2", "description": "Summarise what the workspace contains",
         "action": "summarise", "risk": "low", "args": {}},
    ],
    "tidy workspace": [
        {"id": "s1", "description": "List files in the workspace",
         "action": "list_files", "risk": "low", "args": {"path": "."}},
        {"id": "s2", "description": "Move stray files into folders by type",
         "action": "move_files", "risk": "medium", "args": {}},
        {"id": "s3", "description": "Delete empty folders",
         "action": "delete_empty_dirs", "risk": "high", "args": {}},
    ],
    "backup notes": [
        {"id": "s1", "description": "List note files",
         "action": "list_files", "risk": "low", "args": {"path": "notes"}},
        {"id": "s2", "description": "Copy notes to the backup folder",
         "action": "copy_files", "risk": "medium", "args": {"dest": "backup"}},
    ],
}


def plan_for(goal: str) -> Plan:
    """Build a plan for a known goal, or a safe fallback plan.

    Unknown goals produce a plan with a single low-risk step that only
    asks for clarification — the agent never invents a risky action.
    """
    key = goal.strip().lower()
    template = _TEMPLATES.get(key)
    if template is None:
        return Plan(
            goal=goal,
            steps=[
                Step(
                    id="s1",
                    description=f"Ask the user to clarify the goal: {goal!r}",
                    action="ask_user",
                    risk="low",
                )
            ],
        )
    return Plan(goal=goal, steps=[Step(**s) for s in template])
