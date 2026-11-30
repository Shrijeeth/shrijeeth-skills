# Coordinating a saga

Two styles, per both Richardson and Microsoft.

## Choreography

Richardson: "each local transaction publishes domain events that trigger local transactions in other services." No one owns the whole flow.

His example: Order Service creates a PENDING order and emits `OrderCreated`. Customer Service reserves credit and emits the outcome. Order Service approves or rejects the order.

Microsoft's assessment:
- **Benefits:** good for simple workflows with few participants; no coordinator to build or run; no single point of failure.
- **Drawbacks:** hard to follow as steps are added; "risk of cyclic dependency" between participants; integration testing needs every service running.

Richardson's part 3 adds that the implementation is "scattered around the participating services".

## Orchestration

Richardson: "an orchestrator (object) tells the participants what local transactions to execute." The orchestrator keeps the saga's state, sends commands, and handles replies.

Microsoft's assessment:
- **Benefits:** suits complex workflows and adding participants; "Avoids cyclic dependencies"; clear separation of responsibilities.
- **Drawbacks:** extra coordination logic; "Introduces a point of failure". Mitigate this by persisting state and running more than one orchestrator instance.

## Choosing

| Prefer choreography when | Prefer orchestration when |
|---|---|
| 2 or 3 participants, a stable flow | 4 or more participants, or the flow changes often |
| Teams already publish domain events | You need one place to see a saga's state and debug it |
| Steps are mostly notifications | There are a pivot, timeouts, retries, and human escalation to manage |

This table is this skill's rule of thumb. Mixing is common: orchestrate the core saga, and let downstream reactions (analytics, notifications) be choreographed.

## Workflow engines and libraries

An orchestrator must persist state, retry, time out, and resume after crashes. Writing that by hand is the same trap as writing your own database log. Prefer an existing engine or library: a durable-execution or workflow engine, or a cloud workflow service. Richardson's examples use the Eventuate Tram Sagas framework. Microsoft's compensating-transaction example uses an orchestrator in Azure Container Apps with commands over Azure Service Bus (with dead-letter queues) and state in Azure Cosmos DB.

When evaluating one, check that it:
- persists saga state durably and resumes after a crash without re-running completed steps;
- supports per-step timeouts, retries with backoff, and compensation steps;
- passes a stable ID you can use as an idempotency key;
- shows each running saga's state, and lets an operator resume, retry or finish one by hand.

`scripts/reference_saga.py` shows these mechanics in under 300 lines, for reading and porting.
