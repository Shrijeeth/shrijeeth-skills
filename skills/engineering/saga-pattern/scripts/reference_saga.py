#!/usr/bin/env python3
"""A small, correct reference saga orchestrator with a durable saga log.

Read it, copy it, or port it. In production, prefer a workflow engine or
library that already persists saga state (see COORDINATION.md).

What it demonstrates:
- The saga guarantee (Garcia-Molina and Salem): either every step runs, or the
  steps that ran are compensated in reverse order.
- Step kinds (Microsoft's terms): compensable steps before the pivot, at most
  one pivot (the point of no return), retryable steps after it. After the pivot
  the saga only moves forward; it never compensates past it.
- A durable saga log: every decision is appended (and fsynced) before the next
  action, so a crashed orchestrator resumes exactly where it stopped.
- Idempotency keys: each action and compensation gets a stable key
  (saga id + step + do/undo). Participants use it to ignore duplicates, because
  after a crash the orchestrator cannot know whether its last call took effect.
- Retries before compensation: transient errors are retried; business
  failures (StepFailed) and exhausted retries trigger compensation, or, after
  the pivot, a "needs attention" outcome for a person to resolve.

Standard library only, Python 3.8+. Run `python3 reference_saga.py selftest`
to crash the orchestrator at every boundary and check each effect happens once.
"""

import json
import os
import sys
import tempfile
from typing import Callable, Dict, List, NamedTuple, Optional


class StepFailed(Exception):
    """A business failure: retrying will not help (e.g. insufficient credit)."""


class TransientError(Exception):
    """A temporary failure: worth retrying (e.g. timeout, 503)."""


class Step(NamedTuple):
    name: str
    action: Callable[[dict, str], None]                 # (context, idempotency_key)
    compensation: Optional[Callable[[dict, str], None]] = None
    kind: str = "compensable"                           # "compensable", "pivot" or "retryable"
    max_attempts: int = 3


# ---------------------------------------------------------------- saga log

class SagaLog:
    """Append-only JSON lines, fsynced per record; a torn last line is ignored."""

    def __init__(self, path: str) -> None:
        self.path = path

    def append(self, saga_id: str, event: str, step: Optional[str] = None, **extra) -> None:
        record = dict(saga=saga_id, event=event, step=step, **extra)
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    def events(self, saga_id: str) -> List[dict]:
        if not os.path.exists(self.path):
            return []
        out = []
        with open(self.path, encoding="utf-8") as handle:
            for line in handle:
                try:
                    record = json.loads(line)
                except ValueError:
                    break                                # torn tail from a crash mid-append
                if record.get("saga") == saga_id:
                    out.append(record)
        return out


# ---------------------------------------------------------------- orchestrator

def validate(steps: List[Step]) -> None:
    kinds = [s.kind for s in steps]
    if any(k not in ("compensable", "pivot", "retryable") for k in kinds):
        raise ValueError("unknown step kind in %r" % kinds)
    if kinds.count("pivot") > 1:
        raise ValueError("a saga has at most one pivot")
    pivot = kinds.index("pivot") if "pivot" in kinds else None
    for i, step in enumerate(steps):
        after_pivot = pivot is not None and i > pivot
        if after_pivot and step.kind != "retryable":
            raise ValueError("step %r follows the pivot, so it must be retryable" % step.name)
        later_can_fail = any(s.kind in ("compensable", "pivot") for s in steps[i + 1:])
        if later_can_fail and step.compensation is None:
            raise ValueError("step %r needs a compensation: a later step can fail" % step.name)


def run_saga(saga_id: str, steps: List[Step], context: dict, log: SagaLog,
             crash: Callable[[str], None] = lambda point: None) -> str:
    """Run or resume a saga. Returns "completed", "compensated" or "needs_attention".

    `crash(point)` is a test hook called at every boundary; raising from it simulates
    the orchestrator dying there. Calling run_saga again with the same id resumes.
    """
    validate(steps)
    history = log.events(saga_id)
    for record in history:
        if record["event"] == "finished":
            return record["outcome"]
    done = [r["step"] for r in history if r["event"] == "step_done"]
    undone = {r["step"] for r in history if r["event"] == "compensated"}
    compensating = any(r["event"] == "compensating" for r in history)
    if not history:
        log.append(saga_id, "started")
    pivot_index = next((i for i, s in enumerate(steps) if s.kind == "pivot"), None)

    def call(step: Step, fn: Callable[[dict, str], None], key: str, attempts: int) -> None:
        last: Optional[Exception] = None
        for _ in range(attempts):
            try:
                crash("before:" + key)
                fn(context, key)
                crash("after:" + key)                    # effect happened, log not yet written
                return
            except TransientError as err:
                last = err
        raise TransientError("gave up after %d attempts: %s" % (attempts, last))

    if not compensating:
        for index, step in enumerate(steps):
            if step.name in done:
                continue
            past_pivot = pivot_index is not None and index > pivot_index
            try:
                call(step, step.action, "%s:%s:do" % (saga_id, step.name), step.max_attempts)
            except (StepFailed, TransientError) as err:
                if past_pivot:
                    log.append(saga_id, "finished", step.name, outcome="needs_attention", error=str(err))
                    return "needs_attention"            # never compensate past the pivot
                log.append(saga_id, "compensating", step.name, error=str(err))
                compensating = True
                break
            log.append(saga_id, "step_done", step.name)
            crash("logged:%s" % step.name)
            done.append(step.name)
        else:
            log.append(saga_id, "finished", outcome="completed")
            return "completed"

    # Compensate completed steps in reverse order. Compensations are retried until they succeed;
    # if they cannot, a person must step in (the saga cannot finish on its own).
    by_name = {s.name: s for s in steps}
    for name in reversed(done):
        step = by_name[name]
        if name in undone or step.compensation is None:
            continue
        try:
            call(step, step.compensation, "%s:%s:undo" % (saga_id, name), max(step.max_attempts, 5))
        except TransientError as err:
            log.append(saga_id, "finished", name, outcome="needs_attention", error=str(err))
            return "needs_attention"
        log.append(saga_id, "compensated", name)
        crash("logged-undo:%s" % name)
    log.append(saga_id, "finished", outcome="compensated")
    return "compensated"


# ---------------------------------------------------------------- self test

class Crash(Exception):
    pass


class Participant:
    """A fake service that applies each idempotency key at most once (the Idempotent Consumer pattern)."""

    def __init__(self, name: str, fail_with: Optional[Exception] = None) -> None:
        self.name, self.fail_with = name, fail_with
        self.processed: Dict[str, int] = {}
        self.balance = 0

    def do(self, context: dict, key: str) -> None:
        if self.fail_with is not None:
            raise self.fail_with
        if key not in self.processed:
            self.processed[key] = 1
            self.balance += 1

    def undo(self, context: dict, key: str) -> None:
        if key not in self.processed:
            self.processed[key] = 1
            self.balance -= 1


def _scenario(fail_step: Optional[str], crash_at: Optional[int], log_path: str):
    names = ["order", "credit", "payment", "shipping"]
    participants = {n: Participant(n, StepFailed(n) if n == fail_step else None) for n in names}
    p = participants
    steps = [
        Step("order", p["order"].do, p["order"].undo, "compensable"),
        Step("credit", p["credit"].do, p["credit"].undo, "compensable"),
        Step("payment", p["payment"].do, None, "pivot"),
        Step("shipping", p["shipping"].do, None, "retryable", max_attempts=5),
    ]
    log = SagaLog(log_path)
    boundaries = {"n": 0}

    def crash(point: str) -> None:
        boundaries["n"] += 1
        if crash_at is not None and boundaries["n"] == crash_at:
            raise Crash(point)

    outcome = None
    for _ in range(20):                                   # keep restarting until it finishes
        try:
            outcome = run_saga("saga-1", steps, {}, log, crash)
            break
        except Crash:
            continue
    return outcome, participants, boundaries["n"]


def selftest() -> int:
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        for fail_step, expected in [(None, "completed"), ("order", "compensated"), ("credit", "compensated"),
                                    ("payment", "compensated"), ("shipping", "needs_attention")]:
            _, _, total = _scenario(fail_step, None, os.path.join(tmp, "probe.jsonl"))
            os.remove(os.path.join(tmp, "probe.jsonl"))
            for crash_at in [None] + list(range(1, total + 1)):
                path = os.path.join(tmp, "saga-%s-%s.jsonl" % (fail_step, crash_at))
                outcome, parts, _ = _scenario(fail_step, crash_at, path)
                balances = {n: p.balance for n, p in parts.items()}
                if expected == "completed":
                    ok = balances == {"order": 1, "credit": 1, "payment": 1, "shipping": 1}
                elif expected == "compensated":
                    ok = all(b == 0 for b in balances.values())
                else:                                        # pivot done, forward step stuck
                    ok = balances == {"order": 1, "credit": 1, "payment": 1, "shipping": 0}
                if outcome != expected or not ok:
                    print("FAIL fail_step=%s crash_at=%s outcome=%s balances=%s"
                          % (fail_step, crash_at, outcome, balances))
                    failures += 1
    if failures:
        return 1
    print("OK: every scenario reached the right outcome with each effect applied once, "
          "crashing at every boundary")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        sys.exit(selftest())
    print(__doc__)
