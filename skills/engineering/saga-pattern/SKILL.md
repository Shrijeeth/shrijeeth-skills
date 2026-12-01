---
name: saga-pattern
description: Design, review, or retrofit sagas, which keep data consistent across services or systems with local and compensating transactions instead of distributed transactions. Use when a business operation spans several services, databases or external APIs and must not leave partial state when a step fails, when adding a step to an existing flow that calls several systems in a row (a script, job or handler), or the user asks about sagas, compensating transactions, choreography versus orchestration, the transactional outbox, or idempotent consumers.
---

# Saga pattern

A saga is a sequence of local transactions, each committing in one participant. If a step fails, compensating transactions semantically undo the earlier steps. A saga gives up two things: true **rollback** (compensation is a business operation, such as a refund, not a restore) and **isolation** (other sagas can see partial results).

Background, vocabulary and history for humans: [docs/engineering/saga-pattern](https://github.com/Shrijeeth/shrijeeth-skills/tree/main/docs/engineering/saga-pattern).

## Rules, and the mistake each prevents

1. **One local transaction per step, and no locks across participants.**
2. **Every step that a failing step can follow needs a compensation.** *Prevents:* partial state with no way back.
3. **Order steps by reversibility:** validations and reservations first, then the **pivot** (the irreversible point of no return), then only **retryable** steps. Turn final actions into reservations where you can, such as authorize and then capture.
4. **Never compensate past the pivot.** After it, retry forward. If retries run out, alert a person.
5. **Make every step, compensation and message handler idempotent,** with a stable key such as `saga_id:step:do` or `saga_id:step:undo` that the participant checks. *Prevents:* double charges after a retry, a redelivery or a coordinator restart.
6. **Assume compensations can fail.** Retry them, record progress, and escalate when stuck. A compensation must be safe whether or not the original step took effect.
7. **Save the state change and the outgoing message in one local transaction** (transactional outbox, or event sourcing). *Prevents:* "saved but never told the next service", or the reverse.
8. **Retry transient errors; compensate business failures** once retries are exhausted.
9. **Give every step a timeout.** A participant can hang instead of failing.
10. **Design for concurrent sagas** with countermeasures: a semantic lock (PENDING status), commutative updates, or rereading the value before writing ([ISOLATION.md](ISOLATION.md)).
11. **Make it observable:** one correlation ID, a visible saga state, and an alert for sagas stuck too long.

Do not use a saga when the data can live in one database, when the business cannot tolerate temporary inconsistency, or when retrying alone fixes most failures. Never propose two-phase commit across services as the default.

## Workflows

**A. Design.**
1. List the steps (one local transaction each), with each step's business failure.
2. Classify each as compensable, pivot or retryable, and order them by rule 3.
3. Write each compensation as a business operation.
4. Choose orchestration or choreography ([COORDINATION.md](COORDINATION.md)).
5. Add idempotency keys, timeouts, retry policies and countermeasures.
6. Write the saga as JSON and run the checker. Turn its failure matrix into tests ([DESIGN.md](DESIGN.md)).

**B. Existing systems.** Many processes are already unnamed sagas: chained API calls or multi-database jobs that leave partial state when they fail. Follow [LEGACY.md](LEGACY.md):
1. Document the current steps as a spec, and run the checker.
2. Add a saga log so stuck runs are visible.
3. Add idempotency keys.
4. Automate today's manual cleanup as compensations.
5. Reorder so the irreversible step becomes the pivot.
6. Add an outbox.

**C. Add a step to an existing flow.** Agents usually just append the call, adding one more way to leave partial state or duplicates on a re-run ([LEGACY.md](LEGACY.md#8-adding-a-step-to-an-existing-flow)):
1. Place it by rule 3. Side effects the business can live without (a chat channel, an email) go after the pivot, as retryable steps.
2. Make it safe to re-run: look up or record its result by a stable key first, and treat "already exists" as success.
3. Give it a compensation if a later step can fail; decide whether its failure fails the run.
4. Tell the user what the flow already lacks, with the fix for each (an idempotency key per step, a compensation, reordering so billing comes last). Fix what the new step needs; offer the rest.

**D. Review.** Run the checker on the spec. Then check by hand: a coordinator crash between "step done" and "next step sent", duplicate messages, a compensation failing, and two sagas on one record.

## Scripts

Both need Python 3.8+ and the standard library only.

- **`scripts/saga_check.py`** validates a JSON saga spec and prints a failure matrix that doubles as a test plan.
  - It checks compensations, pivot placement, idempotency and timeouts.
  - The matrix lists, for each failing step, the compensations that run and their order.
  - An example spec is in `examples/create-order.json`.

  ```bash
  python3 <skill-dir>/scripts/saga_check.py saga.json            # report and failure matrix
  python3 <skill-dir>/scripts/saga_check.py sagas.json --fail     # exit 1 on errors
  ```

- **`scripts/reference_saga.py`** is a small orchestrator with a durable saga log, idempotency keys and pivot handling, for reading and porting. `selftest` crashes it at every boundary. In production, prefer a workflow engine ([COORDINATION.md](COORDINATION.md)).

Without Python, write the step table and failure matrix by hand: for each step, list the compensations of the steps before it, in reverse order.

## Reference files

- [DESIGN.md](DESIGN.md): steps, compensations, idempotency, the saga log, the outbox, stuck sagas, telling the client, testing.
- [ISOLATION.md](ISOLATION.md): anomalies and countermeasures.
- [COORDINATION.md](COORDINATION.md): choreography versus orchestration, and what to check in a workflow engine.
- [LEGACY.md](LEGACY.md): turning existing multi-step processes into sagas, and participants you cannot change.
