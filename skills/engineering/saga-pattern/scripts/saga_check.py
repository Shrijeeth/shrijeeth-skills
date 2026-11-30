#!/usr/bin/env python3
"""Check a saga's design and print its failure matrix (a ready-made test plan).

Describe each saga as JSON (one file may hold one saga or a list of them):

    {
      "name": "create-order",
      "steps": [
        {"name": "create_pending_order", "participant": "orders", "type": "compensable",
         "compensation": "reject_order", "compensation_idempotent": true, "timeout_s": 5},
        {"name": "reserve_credit", "participant": "customers", "type": "compensable",
         "compensation": "release_credit", "compensation_idempotent": true, "timeout_s": 5},
        {"name": "charge_card", "participant": "payments", "type": "pivot", "idempotent": true, "timeout_s": 10},
        {"name": "approve_order", "participant": "orders", "type": "retryable", "idempotent": true,
         "timeout_s": 5, "max_attempts": 10}
      ]
    }

Step types (Microsoft's Saga pattern): "compensable" (can be undone by a compensating
transaction), "pivot" (the point of no return; at most one), "retryable" (follows the
pivot, idempotent, retried until it succeeds).

Errors break the saga guarantee; warnings are risks to confirm. Works for a saga you
are designing or one you are documenting from an existing system.

Standard library only, Python 3.8+. Exit codes: 0 when no errors (or no --fail),
1 with --fail when an error is found, 2 on bad input.
"""

import argparse
import json
import sys
from typing import List, NamedTuple, Optional, Sequence

TYPES = ("compensable", "pivot", "retryable")
CAN_FAIL = ("compensable", "pivot")


class Issue(NamedTuple):
    level: str        # "error" or "warning"
    saga: str
    step: str
    rule: str
    message: str


def check(saga: dict) -> List[Issue]:
    name = saga.get("name", "<unnamed>")
    steps = saga.get("steps") or []
    issues: List[Issue] = []

    def add(level: str, step: str, rule: str, message: str) -> None:
        issues.append(Issue(level, name, step, rule, message))

    if not steps:
        add("error", "-", "no-steps", "a saga needs at least one step")
        return issues
    names = [s.get("name", "") for s in steps]
    for n in {n for n in names if names.count(n) > 1}:
        add("error", n, "duplicate-step", "step names must be unique")
    types = [s.get("type") for s in steps]
    for s, t in zip(steps, types):
        if t not in TYPES:
            add("error", s.get("name", "?"), "unknown-type", "type must be one of %s, got %r" % (", ".join(TYPES), t))
    if types.count("pivot") > 1:
        add("error", "-", "many-pivots", "a saga has at most one pivot (point of no return)")
    pivot = types.index("pivot") if "pivot" in types else None

    for i, step in enumerate(steps):
        sname, stype = step.get("name", "?"), step.get("type")
        later_can_fail = any(t in CAN_FAIL for t in types[i + 1:])
        if pivot is not None and i > pivot and stype in CAN_FAIL:
            add("error", sname, "fails-after-pivot",
                "follows the pivot, so it must be retryable: after the point of no return the saga can only "
                "move forward")
        if later_can_fail and not step.get("compensation"):
            add("error", sname, "missing-compensation",
                "a later step can fail, so this step needs a compensating transaction (or move it after the "
                "pivot and make it retryable)")
        if step.get("compensation") and not step.get("compensation_idempotent"):
            add("error", sname, "compensation-not-idempotent",
                "compensations may run more than once (retries, orchestrator restarts); make them idempotent")
        if stype == "retryable" and not step.get("idempotent"):
            add("error", sname, "retryable-not-idempotent", "retryable steps are retried, so they must be idempotent")
        if stype == "retryable" and not step.get("max_attempts"):
            add("warning", sname, "no-retry-policy",
                "no max_attempts: decide how long to retry and who is alerted when retries run out")
        if not step.get("idempotent") and stype != "retryable":
            add("warning", sname, "action-not-idempotent",
                "after a crash or timeout the coordinator cannot tell whether the step ran; make it idempotent "
                "(an idempotency key the participant checks)")
        if not step.get("timeout_s"):
            add("warning", sname, "no-timeout",
                "a participant can hang instead of failing; give every step a timeout")
    if pivot is None and len(steps) > 1:
        add("warning", "-", "no-pivot",
            "no pivot: every step except the last must be compensable. Confirm no step has an effect that "
            "cannot be undone (emails, payments captured, goods shipped)")
    return issues


def failure_matrix(saga: dict) -> List[dict]:
    steps = saga.get("steps") or []
    types = [s.get("type") for s in steps]
    pivot = types.index("pivot") if "pivot" in types else None
    rows = []
    for i, step in enumerate(steps):
        before = steps[:i]
        compensations = [s.get("compensation") for s in reversed(before) if s.get("compensation")]
        after_pivot = pivot is not None and i > pivot
        if step.get("type") == "retryable" or after_pivot:
            rows.append({
                "failing_step": step.get("name"),
                "handling": "retry (up to %s attempts), never compensate" % (step.get("max_attempts") or "?"),
                "compensations": [],
                "final_state": "completed, or needs attention if retries run out",
            })
        else:
            rows.append({
                "failing_step": step.get("name"),
                "handling": "retry transient errors, then compensate",
                "compensations": compensations,
                "final_state": "compensated (semantically undone)" if compensations else "nothing to undo",
            })
    return rows


def render(saga: dict, issues: Sequence[Issue]) -> str:
    out = ["## Saga: %s" % saga.get("name", "<unnamed>"), ""]
    steps = saga.get("steps") or []
    out.append("| # | Step | Participant | Type | Compensation |")
    out.append("|---|---|---|---|---|")
    for i, s in enumerate(steps, 1):
        out.append("| %d | %s | %s | %s | %s |" % (i, s.get("name"), s.get("participant", ""), s.get("type"),
                                                  s.get("compensation") or "-"))
    out += ["", "### Failure matrix (each row is a test case)", "",
            "| If this step fails | Handling | Compensations, in order | Final state |", "|---|---|---|---|"]
    for row in failure_matrix(saga):
        out.append("| %s | %s | %s | %s |" % (row["failing_step"], row["handling"],
                                              ", ".join(row["compensations"]) or "-", row["final_state"]))
    out += ["", "Also test: the coordinator crashing after each step (it must resume from its saga log and "
            "re-send with the same idempotency key), duplicate delivery of every message, and each compensation "
            "failing once.", ""]
    if issues:
        out.append("### Issues")
        for issue in issues:
            out.append("- **%s** `%s` %s: %s" % (issue.level, issue.rule, issue.step, issue.message))
    else:
        out.append("### Issues\n- None.")
    return "\n".join(out)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check a saga design and print its failure matrix.")
    parser.add_argument("spec", help="JSON file describing one saga or a list of sagas")
    parser.add_argument("--json", action="store_true", help="print issues and matrices as JSON")
    parser.add_argument("--fail", action="store_true", help="exit 1 if any error is found")
    args = parser.parse_args(argv)
    try:
        with open(args.spec, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as err:
        parser.error("cannot read %s: %s" % (args.spec, err))
    sagas = data if isinstance(data, list) else [data]
    if not all(isinstance(s, dict) for s in sagas):
        parser.error("the spec must be a saga object or a list of saga objects")

    results = [(s, check(s)) for s in sagas]
    if args.json:
        print(json.dumps([{"name": s.get("name"), "issues": [i._asdict() for i in issues],
                           "failure_matrix": failure_matrix(s)} for s, issues in results], indent=2))
    else:
        print("\n\n".join(render(s, issues) for s, issues in results))
    errors = sum(1 for _, issues in results for i in issues if i.level == "error")
    return 1 if args.fail and errors else 0


if __name__ == "__main__":
    sys.exit(main())
