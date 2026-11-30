# Sagas in existing systems

Many systems already run sagas without the name: a checkout that calls three APIs in a row, a nightly job that updates two databases, an onboarding script. When a step fails, they leave partial state that someone fixes by hand. This file turns those into explicit sagas, one improvement at a time. It is this skill's guidance, built on the sources in [REFERENCES.md](REFERENCES.md).

## 1. Write down what exists

- Trace one real run end to end. List every step that changes data in some system, in order, and which system owns it.
- For each step, note how it fails today, what partial state that leaves, and how people currently clean up. That cleanup is the compensation you will automate.
- Describe it as a saga spec and run the checker. Its errors and warnings are your backlog:

```bash
python3 <skill-dir>/scripts/saga_check.py legacy-checkout.json
```

The failure matrix it prints is also the list of incidents you should be able to reproduce.

## 2. Add a safety net

Before changing the flow, add tests or a staging script that run the process and force a failure at each step, and record the resulting state. Where tests are impossible, run the process with logging that records each step's outcome and correlation ID, and build the inventory from real failures.

## 3. Improve in this order

| Order | Gap | Fix |
|---|---|---|
| 1 | No record of how far a run got | Add a saga log: a table or file with saga ID, input, step reached, and status. Even without automation, operators can see stuck runs. |
| 2 | Retries cause duplicates | Add idempotency keys to each step's call, and a processed-keys check in each participant you control. For external APIs, use their idempotency keys where offered. |
| 3 | Partial state after failure | Automate the manual cleanup as compensations, starting with the most frequent failure. |
| 4 | Irreversible step in the middle | Reorder steps so validations and reservations come first and the irreversible step becomes the pivot. Turn final actions into reservations where the system allows it (authorize, then capture). |
| 5 | Crash between "saved" and "told the next system" | Add a transactional outbox in each participant that publishes events, or a polling relay over a status column. |
| 6 | Concurrent runs corrupt each other | Add a semantic lock (a PENDING status) on the records the saga changes. |
| 7 | Hard to see or resume | Move coordination into one orchestrator or workflow engine, so operators can see, retry and finish sagas. |

## 4. Splitting a monolith transaction

A single database transaction in a monolith becomes a saga only when the data it touches moves into different services. Before splitting:

- Check whether the operation needs isolation that no countermeasure can provide. If so, keep that data together.
- Split one table or aggregate at a time. Until the data moves, keep the local transaction.
- When it moves, write the compensations and countermeasures for the new boundary, then switch.

## 5. Participants you cannot change

Legacy systems, partners and vendor products often cannot accept idempotency keys or emit events.

- **Wrap them in an adapter** you own, which records each request's key and result before calling the system, and returns the stored result on a retry.
- **Detect effects by querying**, when a call times out and the system has no idempotency support: check whether the order or booking exists before retrying.
- **Poll for changes** when the system emits no events, and translate them into saga events in the adapter.
- **Use the system's own reversal operation** (cancel, void, credit note) as the compensation, and accept that it is semantic: fees and history remain.
- **Make it the pivot**, or put it after the pivot, if it has no reversal at all.

## 6. Systems with no tests, no staging, or one server

Start with step 1 of section 3 only: a saga log plus an alert for runs stuck too long. That alone turns silent partial failures into visible ones. Add idempotency and compensations later, one step at a time, verifying each by hand with a written checklist.

## 7. When to stop

Stop when every failure in the failure matrix has an automated outcome (compensated, or completed by retries), or a documented manual procedure with an alert. Steps whose failures are rare and cheap to fix by hand may stay manual. Say so in the saga spec.
