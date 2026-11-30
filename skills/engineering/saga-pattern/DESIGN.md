# Designing a saga

Points with a source say so; the rest is this skill's engineering guidance. `scripts/reference_saga.py` implements the orchestration-side points.

## Steps

- **One local transaction each,** in one participant's store, with a clear business result: order created as PENDING, credit reserved, card charged.
- **Name why each step can fail for business reasons:** insufficient credit, out of stock, card declined. Those failures trigger compensation. Transient failures (timeouts, 503s) trigger retries first.
- **Prefer reservations to final actions before the pivot:** reserve stock rather than ship it, authorize a card rather than capture it. A reservation is easy to compensate (release it), and it doubles as a semantic lock ([ISOLATION.md](ISOLATION.md)).
- **Put irreversible effects at or after the pivot:** capturing money, shipping goods, sending emails, calling a partner with no cancel API.

## Compensations

- **Semantic, not physical.** The paper's airline example: a compensation "cannot simply store in the database the number of seats that existed when Ti ran", because other transactions may have changed the count since. Compensate by applying the inverse business operation (add the seats back), not by restoring old values.
- **Business rules apply.** Microsoft: a cancelled flight may not get a full refund. The compensation may itself charge a fee or create a credit note.
- **Order and parallelism.** Compensations usually run in reverse order of the steps, but Microsoft notes they need not follow exact reverse order, and some can run in parallel.
- **Safe whether or not the original step ran.** After a timeout you may not know whether a step took effect. Its compensation must be a no-op if it did not. Key the compensation to the same idempotency key, so the participant can tell.
- **Cannot be aborted by business rules.** The paper: compensating transactions "are not allowed to call abort-transaction or abort-saga." Design them so they can always succeed eventually. Then retry them, and escalate to a person if they keep failing.
- **Not every step needs one.** The step right before the pivot still does, and steps after the pivot do not.

## Idempotency

The coordinator cannot know whether a call that timed out or crashed took effect, so it repeats it. Every participant must tolerate that.

- Give each action and each compensation a stable key: `saga_id:step:do` and `saga_id:step:undo`.
- In the participant, record processed keys in the same local transaction as the effect. Richardson's Idempotent Consumer uses a table keyed by subscriber and message ID, so "the INSERT will fail if the message has been already processed."
- Or make operations naturally idempotent: set state rather than toggle it, upsert by ID.

## The saga log (orchestration)

- Persist the saga's state durably *before* acting on the next decision: started, step done, compensating, compensated, finished. The paper's saga execution component "require[s] a log to record the activities of sagas", and on recovery a saga without an end record is finished or compensated.
- After a crash, reload the log and continue. Re-send the last step's command with the same idempotency key.
- Store the saga's input data with it, so it can resume without the original request.

## Atomic state change plus message (the outbox)

A participant that commits its change and then publishes an event can crash in between: the change is saved but the event is lost, or the other way round. Richardson's Transactional Outbox:

- Insert the outgoing message into an outbox table *in the same local transaction* as the business change.
- A separate relay publishes outbox rows to the broker, either by polling the table or by tailing the database's transaction log.
- "Messages are guaranteed to be sent if and only if the database transaction commits," in order. The relay may publish a message more than once, so consumers must be idempotent.

Event sourcing is the alternative: the stored events *are* the messages.

## Timeouts, retries, and stuck sagas

- Give every step a timeout. Microsoft notes that detecting failure is hard, because a step may block rather than fail.
- Retry transient errors with backoff and a limit. Retry retryable (post-pivot) steps much longer, because the saga must finish.
- When retries run out after the pivot, or a compensation cannot complete, move the saga to "needs attention", alert with full context, and give operators a way to resume or finish it by hand. The paper's answer to a stuck compensation is manual intervention.
- Microsoft: infrastructure must not lose compensation data, and must allow end-to-end correlation and audit.

## Telling the client

Richardson lists three options for returning a result from a saga that is still running:

1. respond after the saga completes;
2. respond at once with a saga or order ID, which the client polls;
3. respond at once, and notify the client when it completes.

Expose intermediate states honestly (PENDING, CONFIRMED, REJECTED). Do not report success before the pivot has succeeded.

## Testing

- Turn every row of `saga_check.py`'s failure matrix into a test: step N fails, and these compensations run, in this order.
- Crash the coordinator at every boundary: before a call, after a call before logging, after logging. Every effect must happen exactly once (`reference_saga.py selftest`).
- Deliver every message twice, and out of order where the transport allows it.
- Make each compensation fail once, then succeed.
- Run two sagas on the same record at the same time, to check your countermeasures.
