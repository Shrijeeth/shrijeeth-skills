"""Tests for skills/engineering/saga-pattern/scripts (saga_check.py, reference_saga.py).

Run: python3 -m unittest discover -s tests
"""

import contextlib
import copy
import importlib.util
import io
import json
import os
import tempfile
import unittest

SKILL = os.path.join(os.path.dirname(__file__), "..", "skills", "engineering", "saga-pattern")


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SKILL, "scripts", name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = load("saga_check")
saga = load("reference_saga")

with open(os.path.join(SKILL, "examples", "create-order.json"), encoding="utf-8") as _handle:
    EXAMPLE = json.load(_handle)


class SagaCheckTest(unittest.TestCase):
    def rules(self, spec):
        return sorted((i.level, i.rule, i.step) for i in check.check(spec))

    def test_example_is_clean_and_matrix_is_right(self):
        self.assertEqual(self.rules(EXAMPLE), [])
        matrix = {r["failing_step"]: r for r in check.failure_matrix(EXAMPLE)}
        self.assertEqual(matrix["charge_card"]["compensations"], ["release_credit", "reject_order"])
        self.assertEqual(matrix["reserve_credit"]["compensations"], ["reject_order"])
        self.assertEqual(matrix["approve_order"]["compensations"], [])
        self.assertIn("never compensate", matrix["send_confirmation_email"]["handling"])

    def test_structural_errors(self):
        spec = copy.deepcopy(EXAMPLE)
        steps = spec["steps"]
        del steps[1]["compensation"]                         # reserve_credit: later steps can fail
        steps[0]["compensation_idempotent"] = False           # compensation may run twice
        steps[3]["type"] = "compensable"                      # approve_order after the pivot
        steps[4]["idempotent"] = False                        # retryable but not idempotent
        steps.append(dict(steps[2]))                          # a second pivot, duplicate name
        self.assertEqual(self.rules(spec), [
            ("error", "compensation-not-idempotent", "create_pending_order"),
            ("error", "duplicate-step", "charge_card"),
            ("error", "fails-after-pivot", "approve_order"),
            ("error", "fails-after-pivot", "charge_card"),
            ("error", "many-pivots", "-"),
            ("error", "missing-compensation", "approve_order"),
            ("error", "missing-compensation", "charge_card"),              # the appended pivot can still fail
            ("error", "missing-compensation", "reserve_credit"),
            ("error", "missing-compensation", "send_confirmation_email"),
            ("error", "retryable-not-idempotent", "send_confirmation_email"),
        ])

    def test_warnings_for_a_legacy_workflow(self):
        spec = {"name": "legacy-signup", "steps": [
            {"name": "create_account", "type": "compensable", "compensation": "delete_account",
             "compensation_idempotent": True},
            {"name": "provision_mailbox", "type": "compensable"},
        ]}
        self.assertEqual(self.rules(spec), [
            ("warning", "action-not-idempotent", "create_account"),
            ("warning", "action-not-idempotent", "provision_mailbox"),
            ("warning", "no-pivot", "-"),
            ("warning", "no-timeout", "create_account"),
            ("warning", "no-timeout", "provision_mailbox"),
        ])

    def test_cli_fail_flag_and_bad_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = copy.deepcopy(EXAMPLE)
            del bad["steps"][0]["compensation"]
            path = os.path.join(tmp, "bad.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump([EXAMPLE, bad], handle)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(check.main([path, "--fail"]), 1)
            self.assertIn("missing-compensation", out.getvalue())
            self.assertIn("Failure matrix", out.getvalue())
            broken = os.path.join(tmp, "broken.json")
            with open(broken, "w", encoding="utf-8") as handle:
                handle.write("{not json")
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                check.main([broken])
            self.assertEqual(ctx.exception.code, 2)


class ReferenceSagaTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.log = saga.SagaLog(os.path.join(self._tmp.name, "saga.jsonl"))

    def steps(self, parts, retryable_attempts=5):
        return [
            saga.Step("order", parts["order"].do, parts["order"].undo),
            saga.Step("credit", parts["credit"].do, parts["credit"].undo),
            saga.Step("payment", parts["payment"].do, None, "pivot"),
            saga.Step("shipping", parts["shipping"].do, None, "retryable", max_attempts=retryable_attempts),
        ]

    def parts(self, **fail):
        return {n: saga.Participant(n, fail.get(n)) for n in ("order", "credit", "payment", "shipping")}

    def balances(self, parts):
        return {n: p.balance for n, p in parts.items()}

    def test_outcomes(self):
        parts = self.parts()
        self.assertEqual(saga.run_saga("ok", self.steps(parts), {}, self.log), "completed")
        self.assertEqual(self.balances(parts), {"order": 1, "credit": 1, "payment": 1, "shipping": 1})

        parts = self.parts(payment=saga.StepFailed("card declined"))
        self.assertEqual(saga.run_saga("declined", self.steps(parts), {}, self.log), "compensated")
        self.assertEqual(self.balances(parts), {"order": 0, "credit": 0, "payment": 0, "shipping": 0})

        parts = self.parts(shipping=saga.TransientError("warehouse down"))
        self.assertEqual(saga.run_saga("stuck", self.steps(parts), {}, self.log), "needs_attention")
        self.assertEqual(self.balances(parts)["payment"], 1)     # never compensated past the pivot

    def test_finished_saga_is_not_rerun(self):
        parts = self.parts()
        steps = self.steps(parts)
        saga.run_saga("once", steps, {}, self.log)
        self.assertEqual(saga.run_saga("once", steps, {}, self.log), "completed")
        self.assertEqual(self.balances(parts)["order"], 1)

    def test_transient_errors_are_retried_before_compensating(self):
        parts = self.parts()
        calls = {"n": 0}
        original = parts["credit"].do

        def flaky(context, key):
            calls["n"] += 1
            if calls["n"] < 3:
                raise saga.TransientError("timeout")
            original(context, key)

        steps = self.steps(parts)
        steps[1] = saga.Step("credit", flaky, parts["credit"].undo)
        self.assertEqual(saga.run_saga("flaky", steps, {}, self.log), "completed")
        self.assertEqual(calls["n"], 3)

    def test_torn_log_tail_is_ignored(self):
        parts = self.parts()
        saga.run_saga("torn", self.steps(parts), {}, self.log)
        with open(self.log.path, "a", encoding="utf-8") as handle:
            handle.write('{"saga": "torn", "event": "comp')
        self.assertEqual(saga.run_saga("torn", self.steps(parts), {}, self.log), "completed")

    def test_invalid_designs_are_rejected(self):
        parts = self.parts()
        steps = self.steps(parts)
        steps[0] = saga.Step("order", parts["order"].do, None)
        with self.assertRaises(ValueError):
            saga.run_saga("bad", steps, {}, self.log)

    def test_selftest_crashes_at_every_boundary(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(saga.selftest(), 0)

    def test_crash_test_catches_non_idempotent_participants(self):
        # Proves the crash test is not vacuous: without idempotency keys, crashes cause double effects.
        class Careless(saga.Participant):
            def do(self, context, key):
                self.balance += 1

        broken = False
        for crash_at in range(1, 30):
            parts = {n: Careless(n) for n in ("order", "credit", "payment", "shipping")}
            log = saga.SagaLog(os.path.join(self._tmp.name, "careless-%d.jsonl" % crash_at))
            hits = {"n": 0}

            def crash(point, crash_at=crash_at, hits=hits):
                hits["n"] += 1
                if hits["n"] == crash_at:
                    raise saga.Crash(point)

            for _ in range(5):
                try:
                    saga.run_saga("c", self.steps(parts), {}, log, crash)
                    break
                except saga.Crash:
                    continue
            if any(b > 1 for b in self.balances(parts).values()):
                broken = True
        self.assertTrue(broken)


if __name__ == "__main__":
    unittest.main()
