---
name: saga-pattern-orchestrator-timeout-review
tags: [saga-pattern]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Please review this step of our order saga orchestrator.

```python
def charge_step(order):
    key = str(uuid.uuid4())
    for attempt in range(3):
        try:
            charge_id = payments.charge(order.id, order.total, idempotency_key=key + f"-{attempt}", timeout=5)
            break
        except PaymentsTimeout:
            continue
    else:
        inventory.release(order.id)
        orders.mark_failed(order.id)
        bus.publish("OrderFailed", {"order_id": order.id})
        return
    orders.mark_paid(order.id, charge_id)
    bus.publish("OrderPaid", {"order_id": order.id})
```
