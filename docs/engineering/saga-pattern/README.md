# The Saga pattern

A guide for people. The agent skill lives in [skills/engineering/saga-pattern](../../../skills/engineering/saga-pattern/SKILL.md), with its rules, spec checker and reference orchestrator. This page explains the pattern and where it comes from.

## Where it comes from

Hector Garcia-Molina and Kenneth Salem introduced sagas in 1987 to deal with **long-lived transactions**. Holding database locks for a long transaction delays everyone else, and the paper notes that deadlock frequency grows steeply with transaction size. Their answer: a long transaction "is a saga if it can be written as a sequence of transactions that can be interleaved with other transactions." Each transaction Ti gets a **compensating transaction** Ci, and the system guarantees that either T1…Tn all run, or T1…Tj run followed by Cj…C1.

## Why it matters today

In microservices, each service owns its database, so one business operation (place an order: reserve stock, charge the card, arrange shipping) spans several databases. Chris Richardson notes that two-phase commit "is not an option" in that setting. A saga turns the operation into a "reliably coordinated sequence of local transactions", each committing in one service. If a later step fails, compensations undo the earlier ones.

```
Happy path:  create order ─> reserve credit ─> charge card ─> approve order ─> email
                (T1)             (T2)            (T3, pivot)      (T4)           (T5)

Card declined at T3:  release credit (C2) ─> reject order (C1)
After T3 succeeds:    T4 and T5 are retried until they succeed; nothing is compensated
```

## Vocabulary

| Term | Meaning |
|---|---|
| Local transaction (step) | One atomic change in one participant's own data store. |
| Compensating transaction | A business operation that semantically undoes an earlier step: cancel, release, refund. |
| Compensable step | A step that can be undone by a compensation (Microsoft's term). |
| Pivot | "The point of no return": once it succeeds, the saga must complete (Microsoft). |
| Retryable step | A step after the pivot: idempotent and retried until it succeeds (Microsoft). |
| Choreography | Participants react to each other's events, with no central coordinator. |
| Orchestration | A coordinator tells participants what to do and tracks the saga's state. |
| Transactional outbox | Saving the outgoing message in the same local transaction as the change, so neither is lost (Richardson). |
| Countermeasure | A design technique that restores some isolation between concurrent sagas. |

## What sagas do not give you

- **Rollback.** A compensation "undoes, from a semantic point of view, any of the actions performed by Ti, but does not necessarily return the database to the state that existed when the execution of Ti began" (the paper). A refund leaves a record, and maybe a fee.
- **Isolation.** "Sagas may view the partial results of other sagas" (the paper). Concurrent sagas can cause lost updates, dirty reads and fuzzy reads. Countermeasures such as semantic locks (a PENDING status) and commutative updates reduce the risk.

## Choreography or orchestration?

Microsoft's assessment:
- **Choreography** suits simple flows with few participants, and has no coordinator to build or fail. It gets hard to follow as it grows, and risks cyclic dependencies.
- **Orchestration** suits complex flows, keeps responsibilities clear, and avoids cycles. It adds coordination logic and a component that must not fail.

## Adding a step to a flow you already have

Most saga work is not a new design but one more call in an existing script or handler: "also create a Slack channel". Appending the call is the common mistake. If the new step fails, the earlier steps stay done. If the flow runs again (a cron job, a redelivered message, a person pressing retry), every step runs again, including ones that charge money.

Before adding the call, ask:

- **Where does it go?** Side effects the business can live without belong after the point of no return, as steps that are retried until they succeed.
- **What if it runs twice?** Look it up or record its result by a stable key first, and treat "already exists" as success.
- **What if a later step fails?** Undo it as part of the compensations, or decide to keep it and say why.
- **What does the flow already lack?** Say so, and fix it separately; one feature change should not try to rebuild the whole flow.

## When not to use a saga

- The data can live in one database: one local transaction is simpler and isolated.
- The business cannot tolerate temporary inconsistency, or no compensation can restore a valid state.
- Most failures are transient, and retrying alone fixes them.

## Further reading

- [REFERENCES.md](REFERENCES.md): the sources, and how the 1987 paper was read.
