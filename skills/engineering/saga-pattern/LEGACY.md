# Sagas in existing systems

Many systems already run sagas without the name: a checkout that calls three APIs in a row, a nightly job that updates two databases, an onboarding script. When a step fails, they leave partial state that someone fixes by hand. This file turns those into explicit sagas, one improvement at a time. It is this skill's guidance.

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

## 8. Adding a step to an existing flow

The most common saga change is a new step in a flow that already exists: "also create a Slack channel", "also register the customer with the tax service". Appending the call is the usual mistake. If the new step fails, earlier steps stay done; if the flow is re-run (a cron job, a queue redelivery, a person pressing retry), earlier steps and the new one run again.

Before writing the call, answer:

| Question | Typical answer |
|---|---|
| Is it compensable, the pivot, or retryable? | Most added steps are side effects that can be retried: place them after the pivot. |
| What happens if the flow is re-run after this step succeeded? | It must not create a second one. Look it up by a stable key (the run or signup ID, a deterministic name) or store its ID before moving on, and treat "already exists" as success. |
| What happens if a later step fails? | Undo it (archive, delete, cancel) as part of the compensations, or leave it and say why. |
| Should its failure fail the run? | Not if the business can live without it and the earlier steps are not safe to re-run; record the failure and retry it on its own instead. |
| Where is progress recorded? | Record its result with the rest of the run's state, so a re-run skips it. |

A sketch, in Python, for a step added after a tenant is created. The pattern is the same in any language:

```python
channel_id = db.get_channel(signup_id)                  # recorded by an earlier run?
if channel_id is None:
    channel_id = slack.find_channel(name) or slack.create_channel(name)   # "already exists" is success
    db.save_channel(signup_id, channel_id)              # record before the next step
```

If the flow has no saga log, no idempotency and no compensations, do not fix all of it inside the feature change. Make the new step safe, tell the user what the flow already lacks, and offer section 3 as the follow-up.

