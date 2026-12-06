"""Minimal example: run Quati Core on a local folder.

    python examples/demo.py

Safe by design: it only works inside a temporary directory and
prints the plan, the approvals and the audit trail.
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quati.agent import Quati


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        sandbox = Path(tmp) / "workspace"
        sandbox.mkdir()
        (sandbox / "notes.txt").write_text("remember to back up\n", encoding="utf-8")

        agent = Quati(sandbox=sandbox)
        agent.memory.remember("owner", "Marcelo Sampaio")

        plan = agent.propose("check workspace")
        print("Plan:", plan.to_dict())
        print("Results:", agent.run(plan))
        print("Status:", agent.status())
        print("Audit valid:", agent.audit.verify()[0])


if __name__ == "__main__":
    main()
