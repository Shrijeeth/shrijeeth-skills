from app.domain.order import Order
from adapters.db.models import OrderRow

class SqlOrderRepository:
    def __init__(self, session): self.session = session
    def get(self, order_id):
        row = self.session.get(OrderRow, order_id)
        return Order(id=row.id, customer_id="", status=row.status) if row else None
    def save(self, order):
        row = self.session.get(OrderRow, order.id)
        row.status = order.status
        self.session.commit()
