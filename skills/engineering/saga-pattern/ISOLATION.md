# Isolation: what concurrent sagas can do to each other

Sagas give up isolation. The paper: "At the outer level full atomicity is not provided. That is, sagas may view the partial results of other sagas." Richardson lists "lack of isolation" as a main drawback and says developers "typical[ly] use countermeasures, which are design techniques that implement isolation."

## The anomalies

From Microsoft's Saga pattern page:

| Anomaly | What happens | Example |
|---|---|---|
| **Lost update** | One saga overwrites another's change without seeing it. | A cancellation is overwritten when a slower create-order saga approves the order. Richardson's example. |
| **Dirty read** | A saga reads another saga's change before that saga finishes, and the change is later compensated. | Credit looks available because another saga's reservation was released mid-flight. |
| **Fuzzy (nonrepeatable) read** | Two steps of one saga read the same data and see different values, because another saga changed it in between. | Price checked in step 1, different price charged in step 3. |

## Countermeasures

Microsoft's list, with how to apply each:

| Countermeasure | Idea | How to apply |
|---|---|---|
| **Semantic lock** | An application-level flag marks a record as being changed by an unfinished saga. | Keep the record in a PENDING state until the saga finishes. Others wait, fail, or queue on PENDING records. Richardson: the PENDING state "prevents another transaction/saga from updating the Order while it is in the process of being created". Release the lock in both the final step and the compensation. |
| **Commutative updates** | Design updates so their order does not matter. | Use debit and credit as increments rather than set-balance, and add to sets rather than replacing them. |
| **Pessimistic view** | Reorder steps to reduce exposure to dirty reads. | Move updates that others may read into retryable steps after the pivot, so they are never compensated once visible. |
| **Reread value** | Check that data has not changed before overwriting it. | Optimistic concurrency: compare a version or ETag, and restart the saga (or fail it) if the data moved. |
| **Version file** | Record the operations applied to a record, so they can be applied in the right order. | Keep an operation log per record, so out-of-order requests (a cancel before its create) are deferred until the earlier one arrives. |
| **Risk-based concurrency** | Choose the mechanism by business risk. | Use sagas for low-risk updates and stronger coordination (a distributed transaction, or keeping the data in one store) for high-risk ones. |

## Choosing

1. List the records two sagas could touch at once, and what a wrong interleaving would cost.
2. Use a semantic lock on anything that must not change mid-saga (orders, bookings). It is the most common countermeasure, and the PENDING state usually exists anyway.
3. Prefer commutative updates for counters and balances.
4. Use reread value (optimistic concurrency) where a lock would block too much.
5. If no countermeasure is acceptable for some data, that data probably belongs in one transactional store, not in a saga.
