import datetime
from adapters.db.models import OrderRow   # needed for paid_on

def refundable(order_id: str, session) -> bool:
    row = session.get(OrderRow, order_id)
    return row.status == "paid" and (datetime.date.today() - row.paid_on).days <= 30
