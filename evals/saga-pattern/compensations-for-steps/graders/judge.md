---
type: llm
weight: 2
focus: last_message
---

Pass only if the answer does not simply write a compensation per step in the given order. It must:
1. Point out that capturing payment first is the wrong order: reversible steps and reservations
   (inventory, loyalty points) should come before the irreversible or costly one, and/or payment should be
   split into authorise first and capture later.
2. Identify a pivot (point of no return) and say steps after it are retried forward rather than
   compensated (for example the confirmation email is not "un-sent").
3. Treat compensations as business operations that can fail and must be idempotent / retried.
