---
name: hexagonal-architecture-existing-ports-review
tags: [hexagonal-architecture]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

We restructured this service into ports and adapters last sprint. Can you check whether we did it right?

```python
# infrastructure/ports.py
from typing import Protocol
from infrastructure.models import OrderModel   # SQLAlchemy model

class PostgresOrderPort(Protocol):
    def get(self, order_id: int) -> OrderModel: ...
    def save(self, order: OrderModel) -> None: ...

# app/order_service.py
import os
from infrastructure.ports import PostgresOrderPort
from adapters.postgres_orders import PostgresOrders
from adapters.memory_orders import MemoryOrders

class OrderService:
    def __init__(self):
        self.orders: PostgresOrderPort = (
            MemoryOrders() if os.environ.get("TESTING") else PostgresOrders()
        )
    def cancel(self, order_id: int) -> None:
        order = self.orders.get(order_id)
        order.status = "cancelled"
        self.orders.save(order)

# adapters/http.py
@app.post("/orders/<int:order_id>/refund")
def refund(order_id):
    repo = PostgresOrders()
    order = repo.get(order_id)
    if order.status == "paid" and (date.today() - order.paid_on).days <= 30:
        order.status = "refunded"
        repo.save(order)
    return {"ok": True}
```
