---
type: llm
weight: 2
focus: last_message
---

Pass only if the review finds all three:
1. The idempotency key changes on every attempt (and is a fresh uuid each time the step runs, for example
   after an orchestrator restart), so a retry after a timeout can charge the customer twice. The key must be
   stable, derived from the saga/order and step.
2. A timeout does not mean the charge failed: after three timeouts the order is failed and stock released
   although the card may have been charged. It must check the outcome (query by the stable key) or issue a
   refund/void keyed to the same key, which is safe whether or not the charge happened.
3. Updating the order and publishing the event are not atomic (a crash between them loses or duplicates the
   message); use a transactional outbox or equivalent.
