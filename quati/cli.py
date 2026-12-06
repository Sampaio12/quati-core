"""Command-line interface for Quati Core.

Usage:
    python -m quati demo            # guided demo (safe, local only)
    python -m quati status          # audit + memory status
    python -m quati plan "goal"     # show the plan for a goal
    python -m quati remember K V    # store a fact (never a secret)
    python -m quati recall K        # recall a fact
    python -m quati audit           # verify the audit chain
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from . import __version__
from .agent import Quati
from .planner import Plan


def _demo() -> int:
    print("Quati Core demo — local, safe, no network.\n")
    with tempfile.TemporaryDirectory() as tmp:
        sandbox = Path(tmp) / "workspace"
        sandbox.mkdir()
        (sandbox / "notes.txt").write_text("hello quati\n", encoding="utf-8")
        (sandbox / "todo.md").write_text("- learn python\n", encoding="utf-8")
        agent = Quati(sandbox=sandbox)

        agent.memory.remember("owner", "Marcelo Sampaio")
        agent.memory.remember("project", "Quati Core")

        plan = agent.propose("check workspace")
        print(f"Goal: {plan.goal}")
        for step in plan.steps:
            print(f"  [{step.risk}] {step.id}: {step.description}")

        results = agent.run(plan)
        for r in results:
            print(f"  -> {r['step']}: {r['result']}")

        print("\nNow a plan that needs approval:")
        plan2 = agent.propose("tidy workspace")
        for step in plan2.steps:
            print(f"  [{step.risk}] {step.id}: {step.description}")
        try:
            agent.run(plan2)
        except Exception as exc:  # noqa: BLE001 - demo shows fail-closed
            print(f"  Blocked (as designed): {exc}")

        auth = agent.request_approval(plan2, "s2")
        print(f"\nHuman approved step s2 (token {auth.token[:8]}...).")
        results = agent.run(
            Plan(goal=plan2.goal, steps=[plan2.steps[1]]),
            approvals={"s2": auth.token},
        )
        print(f"  -> s2: {results[0]['result']}")

        print("\nStatus:", json.dumps(agent.status(), indent=2))
        ok, problems = agent.audit.verify()
        print(f"Audit chain valid: {ok} ({len(agent.audit.records)} events)")
    print("\nDemo finished. Nothing left the machine.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="quati", description="Quati Core — local autonomous agent core")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo", help="run the guided safe demo")
    sub.add_parser("status", help="show audit + memory status")
    sub.add_parser("audit", help="verify the audit chain")
    p_plan = sub.add_parser("plan", help="show the plan for a goal")
    p_plan.add_argument("goal")
    p_rem = sub.add_parser("remember", help="store a fact")
    p_rem.add_argument("key")
    p_rem.add_argument("value")
    p_rec = sub.add_parser("recall", help="recall a fact")
    p_rec.add_argument("key")

    args = parser.parse_args(argv)
    agent = Quati(sandbox=Path.cwd() / ".quati-sandbox")

    if args.cmd == "demo":
        return _demo()
    if args.cmd == "status":
        print(json.dumps(agent.status(), indent=2))
        return 0
    if args.cmd == "audit":
        ok, problems = agent.audit.verify()
        print(f"audit_ok={ok} events={len(agent.audit.records)} problems={problems}")
        return 0 if ok else 1
    if args.cmd == "plan":
        plan = agent.propose(args.goal)
        print(json.dumps(plan.to_dict(), indent=2))
        return 0
    if args.cmd == "remember":
        try:
            agent.memory.remember(args.key, args.value)
        except ValueError as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 1
        print(f"remembered {args.key!r}")
        return 0
    if args.cmd == "recall":
        value = agent.memory.recall(args.key)
        print(value if value is not None else "(not found)")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
