"""Tests for Quati Core — audit chain, memory, planner, policy, executor, agent."""

import json
import os
import tempfile
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from quati.agent import Quati
from quati.audit import AuditChain
from quati.executor import ExecutionError, Executor
from quati.memory import Memory
from quati.planner import Plan, Step, plan_for
from quati.policy import AuthorizationError, AuthorizationStore

KEY = bytes.fromhex("11" * 32)


class TestAuditChain(unittest.TestCase):
    def test_append_and_verify_signed(self):
        chain = AuditChain(key=KEY)
        chain.append("plan_proposed", {"goal": "x"})
        chain.append("step_executed", {"step": "s1"})
        ok, problems = chain.verify()
        self.assertTrue(ok, problems)
        self.assertTrue(all(r.signed for r in chain.records))

    def test_tamper_detected(self):
        chain = AuditChain(key=KEY)
        chain.append("plan_proposed", {"goal": "x"})
        chain.records[0].payload["goal"] = "tampered"
        ok, problems = chain.verify()
        self.assertFalse(ok)
        self.assertTrue(problems)

    def test_unsigned_without_key(self):
        chain = AuditChain(key=None)
        os.environ.pop("QUATI_HMAC_KEY", None)
        chain.append("event", {})
        self.assertFalse(chain.records[0].signed)
        ok, _ = chain.verify()
        self.assertTrue(ok)

    def test_jsonl_roundtrip(self):
        chain = AuditChain(key=KEY)
        chain.append("a", {"n": 1})
        chain.append("b", {"n": 2})
        restored = AuditChain.from_jsonl(chain.to_jsonl(), key=KEY)
        ok, problems = restored.verify()
        self.assertTrue(ok, problems)
        self.assertEqual(len(restored.records), 2)


class TestMemory(unittest.TestCase):
    def test_remember_recall_forget(self):
        mem = Memory()
        mem.remember("owner", "Marcelo Sampaio")
        self.assertEqual(mem.recall("owner"), "Marcelo Sampaio")
        self.assertTrue(mem.forget("owner"))
        self.assertIsNone(mem.recall("owner"))
        mem.close()

    def test_secret_refused(self):
        mem = Memory()
        with self.assertRaises(ValueError):
            mem.remember("api_key", "sk-123456")
        with self.assertRaises(ValueError):
            mem.remember("note", "my password is hunter2")
        mem.close()

    def test_episodes(self):
        mem = Memory()
        mem.log_episode("plan", "did a thing", {"steps": 2})
        recent = mem.recent_episodes()
        self.assertEqual(len(recent), 1)
        self.assertEqual(recent[0]["kind"], "plan")
        mem.close()

    def test_persists_to_sqlite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mem.db"
            mem = Memory(path)
            mem.remember("project", "Quati Core")
            mem.close()
            mem2 = Memory(path)
            self.assertEqual(mem2.recall("project"), "Quati Core")
            mem2.close()


class TestPlanner(unittest.TestCase):
    def test_known_goal(self):
        plan = plan_for("check workspace")
        self.assertEqual(len(plan.steps), 2)
        self.assertFalse(plan.needs_approval())

    def test_risky_goal_needs_approval(self):
        plan = plan_for("tidy workspace")
        self.assertTrue(plan.needs_approval())
        self.assertEqual(len(plan.high_risk_steps()), 1)

    def test_unknown_goal_is_safe_fallback(self):
        plan = plan_for("delete the internet")
        self.assertEqual(len(plan.steps), 1)
        self.assertEqual(plan.steps[0].action, "ask_user")
        self.assertEqual(plan.steps[0].risk, "low")

    def test_bad_risk_rejected(self):
        with self.assertRaises(ValueError):
            Step(id="s1", description="x", action="list_files", risk="extreme")


class TestPolicy(unittest.TestCase):
    def test_single_use(self):
        store = AuthorizationStore()
        auth = store.request("g", "s1")
        store.consume(auth.token, "g", "s1")
        with self.assertRaises(AuthorizationError):
            store.consume(auth.token, "g", "s1")

    def test_wrong_step_rejected(self):
        store = AuthorizationStore()
        auth = store.request("g", "s1")
        with self.assertRaises(AuthorizationError):
            store.consume(auth.token, "g", "s2")

    def test_unknown_token_rejected(self):
        store = AuthorizationStore()
        with self.assertRaises(AuthorizationError):
            store.consume("nope", "g", "s1")

    def test_agent_cannot_self_approve(self):
        store = AuthorizationStore()
        with self.assertRaises(AuthorizationError):
            store.request("g", "s1", approver="agent")

    def test_expired_rejected(self):
        store = AuthorizationStore()
        auth = store.request("g", "s1", ttl_seconds=1)
        auth.expires_at = 0  # force expiry
        with self.assertRaises(AuthorizationError):
            store.consume(auth.token, "g", "s1")


class TestExecutor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sandbox = Path(self.tmp.name) / "ws"
        self.agent = Quati(sandbox=self.sandbox)

    def tearDown(self):
        self.tmp.cleanup()

    def test_low_risk_runs_without_auth(self):
        plan = plan_for("check workspace")
        results = self.agent.run(plan)
        self.assertEqual(len(results), 2)

    def test_medium_risk_blocked_without_auth(self):
        plan = plan_for("backup notes")
        with self.assertRaises(ExecutionError):
            self.agent.run(plan)

    def test_medium_risk_runs_with_auth(self):
        plan = plan_for("backup notes")
        auth = self.agent.request_approval(plan, "s2")
        results = self.agent.run(plan, approvals={"s2": auth.token})
        self.assertEqual(results[1]["result"]["copied"], 0)

    def test_high_risk_needs_confirmation_too(self):
        plan = plan_for("tidy workspace")
        auth = self.agent.request_approval(plan, "s3")
        with self.assertRaises(ExecutionError):
            self.agent.run(
                Plan(goal=plan.goal, steps=[plan.steps[2]]),
                approvals={"s3": auth.token},
            )

    def test_unknown_action_blocked(self):
        executor = Executor(self.sandbox, self.agent.audit, self.agent.auth_store)
        with self.assertRaises(ExecutionError):
            executor.run_step("g", Step(id="s1", description="x", action="rm -rf /"))

    def test_path_escape_blocked(self):
        executor = Executor(self.sandbox, self.agent.audit, self.agent.auth_store)
        with self.assertRaises(ExecutionError):
            executor.run_step(
                "g", Step(id="s1", description="x", action="list_files",
                          args={"path": "../.."}))


class TestAgent(unittest.TestCase):
    def test_full_loop_and_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            agent = Quati(sandbox=Path(tmp) / "ws")
            plan = agent.propose("check workspace")
            agent.run(plan)
            status = agent.status()
            self.assertTrue(status["audit_ok"])
            self.assertGreater(status["audit_events"], 0)

    def test_broken_audit_blocks_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            agent = Quati(sandbox=Path(tmp) / "ws")
            agent.audit.append("x", {})
            agent.audit.records[0].prev_hmac = "tampered"
            with self.assertRaises(RuntimeError):
                agent.run(plan_for("check workspace"))


if __name__ == "__main__":
    unittest.main()
