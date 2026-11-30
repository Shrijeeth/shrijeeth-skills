---
name: saga-pattern
description: Design, review, or retrofit sagas, which keep data consistent across services or systems without distributed transactions by using local transactions plus compensating transactions. Use when a business operation spans several services, databases or external APIs; the user mentions sagas, compensating transactions, choreography or orchestration, distributed transactions, two-phase commit alternatives, the transactional outbox, idempotent consumers, or long-running workflows; or an existing multi-step process leaves partial state behind when a step fails.
---

# Saga pattern

**The original idea** (Hector Garcia-Molina and Kenneth Salem, "Sagas", 1987): a long-lived transaction "is a saga if it can be written as a sequence of transactions that can be interleaved with other transactions." Each transaction Ti has a compensating transaction Ci. The system then guarantees that "either the sequence T1, T2, ..., Tn ... or the sequence T1, T2, ..., Tj, Cj, ..., C2, C1 for some 0 ≤ j < n will be executed."

**Today's use** (Chris Richardson, microservices.io; Microsoft's Azure Architecture Center): when each service owns its database and two-phase commit "is not an option", implement a business transaction that spans services as a saga. A saga is "a reliably coordinated sequence of local transactions": each step commits locally and triggers the next. If a step fails, compensating transactions undo the earlier steps.

What a saga does **not** give you:

- **Rollback.** Compensation "undoes, from a semantic point of view, any of the actions performed by Ti, but does not necessarily return the database to the state that existed when the execution of Ti began" (the paper). Refunding a charge is not the same as never charging.
- **Isolation.** "Sagas may view the partial results of other sagas" (the paper). Concurrent sagas can cause lost updates, dirty reads and fuzzy reads unless you add countermeasures. See [ISOLATION.md](ISOLATION.md).

## Vocabulary

- **Local transaction (step):** one atomic change in one participant's own data store.
- **Participant:** the service or system that runs a step.
- **Compensating transaction (compensation):** a step that semantically undoes an earlier one: cancel, release, refund, or mark rejected.
- **Compensable / pivot / retryable steps** (Microsoft's terms):
  - **Compensable** steps can be undone.
  - The **pivot** is "the point of no return": once it succeeds, the saga must complete.
  - **Retryable** steps follow the pivot. They are idempotent and are retried until the saga reaches its final state.
- **Choreography:** participants react to each other's events, with no central coordinator.
- **Orchestration:** an orchestrator tells each participant what to do and tracks the saga's state.
- **Saga log:** the durable record of which steps and compensations have completed. The paper's saga execution component keeps one; an orchestrator or workflow engine does today.
- **Countermeasure:** a design technique that restores some isolation, such as a semantic lock or commutative updates.

## The rules

1. **Every step is a local transaction.** It commits in one participant's store. A saga never holds locks across participants.
2. **Every step that a failing step can follow needs a compensation.** Richardson: each step "followed by a step that can fail (for business reasons) must have a corresponding compensating transaction."
3. **Order steps by reversibility.** Put validations and reversible work first, the pivot (irreversible or hardest to undo) next, and only retryable work after it. Microsoft: define the points of no return and put them after critical validations.
4. **Never compensate past the pivot.** After it, the saga only moves forward. If forward steps keep failing, alert a person instead.
5. **Everything is idempotent.** Steps, compensations and message handlers can run more than once: after retries, redelivery, or a coordinator restart. Pass an idempotency key and let the participant ignore duplicates (Richardson's Idempotent Consumer).
6. **Compensations can fail too.** Retry them, record progress so they resume where they stopped, and escalate to a person when they cannot finish. The paper calls a saga whose compensation cannot run "stuck". Microsoft says to raise an alert with detailed failure information.
7. **Update state and send the message atomically.** A participant must commit its change and publish the event or command together, or a crash leaves them out of step. Use the Transactional Outbox (or event sourcing) rather than a distributed transaction (Richardson).
8. **Retry transient errors, compensate business failures.** Microsoft: retry transient errors before compensating, and compensate only when retries are exhausted or the failure cannot be recovered.
9. **Every step has a timeout.** A participant can hang instead of failing (Microsoft). Decide what a timeout means: retry, compensate, or ask a person.
10. **Design for concurrent sagas.** Assume another saga can read or change the same records in between your steps, and choose countermeasures deliberately ([ISOLATION.md](ISOLATION.md)).
11. **Make the saga observable.** Use one correlation ID across all steps, a visible saga state, and an alert on sagas stuck in a state too long.

## When to use it, and when not

Use it, per Microsoft, when "you need to ensure data consistency in a distributed system without tight coupling" and must compensate if a step fails. Typical cases: orders spanning inventory, payment and shipping; account provisioning across several systems; bookings across several providers.

Do not use it, or reconsider, when:

- the data can live in **one database**: one local transaction is simpler and gives you real isolation;
- the operation **cannot tolerate temporary inconsistency**, or no compensation can reliably restore a valid state (Microsoft's compensating-transaction guidance);
- the steps are **tightly coupled**, or there are **cyclic dependencies** between participants (Microsoft);
- **most failures are transient** and retrying alone fixes them (Microsoft).

## Workflows

Pick the one that matches the request.

### A. Designing a saga

1. List the steps, each one local transaction in one participant, with the business reason each could fail.
2. Classify each step as compensable, the pivot, or retryable, and order them by rule 3.
3. Write each compensation as a business operation ("release the reservation", "issue a refund"), and decide what it means when the original step has partly taken effect or never ran.
4. Choose coordination: orchestration or choreography ([COORDINATION.md](COORDINATION.md)).
5. Make every step and compensation idempotent, and give every step a timeout and retry policy.
6. Pick countermeasures for concurrent sagas ([ISOLATION.md](ISOLATION.md)).
7. Describe the saga as JSON and run `scripts/saga_check.py`. Fix its errors, and turn its failure matrix into tests.

Details: [DESIGN.md](DESIGN.md).

### B. Bringing sagas to an existing system

Most real sagas start as a multi-step process that already leaves partial state behind when it fails: a script, a job, a chain of API calls, or a monolith being split. Follow [LEGACY.md](LEGACY.md): document the current steps as a saga spec, run the checker to see what is missing, then add idempotency, compensations, a saga log and an outbox one step at a time.

### C. Reviewing a saga

1. Write down or extract the steps as a spec, then run the checker.
2. Check rules 1 to 11 by hand. Look closely at what happens on a coordinator crash between "step done" and "next step sent", duplicate messages, a compensation failing, and two sagas touching the same record.
3. Report each gap with the rule broken and the inconsistency it allows.

## Scripts

Both live in this skill's `scripts/` folder. They need Python 3.8+ and the standard library only.

**`saga_check.py`** checks a saga spec and prints its failure matrix, which doubles as a test plan.

- **What it checks:**
  - every step that a failing step can follow has a compensation;
  - there is at most one pivot, and only retryable steps follow it;
  - compensations and retryable steps are idempotent;
  - timeouts and retry policies are set.
- **The failure matrix:** for every step that fails, which compensations run and in what order.
- **Specs:** an example is in `examples/create-order.json`. It works for sagas you are designing or ones you are documenting from an existing system.

```bash
python3 <skill-dir>/scripts/saga_check.py saga.json            # report and failure matrix
python3 <skill-dir>/scripts/saga_check.py sagas.json --fail     # exit 1 on errors, for a review gate
```

Without Python, apply rules 2 to 5 to the step table by hand and write the matrix yourself: for each step, list the compensations of the steps before it, in reverse.

**`reference_saga.py`** is a small orchestrator with a durable saga log, idempotency keys, retries before compensation, pivot handling, and a "needs attention" outcome. Run `python3 reference_saga.py selftest` to crash it at every boundary and confirm every effect still happens exactly once. It is a reference to read and port; in production, prefer a workflow engine or library ([COORDINATION.md](COORDINATION.md)).

## Reference files

- [DESIGN.md](DESIGN.md): step design, compensations, idempotency keys, the saga log, the outbox, timeouts, telling the client the outcome, and testing.
- [ISOLATION.md](ISOLATION.md): the anomalies concurrent sagas cause, and the countermeasures for each.
- [COORDINATION.md](COORDINATION.md): choreography vs orchestration, and workflow engines.
- [LEGACY.md](LEGACY.md): turning existing multi-step processes and monolith transactions into sagas.
- [REFERENCES.md](REFERENCES.md): sources.
