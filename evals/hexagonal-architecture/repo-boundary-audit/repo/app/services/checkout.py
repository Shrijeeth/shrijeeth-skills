from app.ports import OrderRepository, ForChargingPayments
from app.services.pricing import price_order

class Checkout:
    def __init__(self, orders: OrderRepository, payments: ForChargingPayments, customers):
        self.orders, self.payments, self.customers = orders, payments, customers

    def place(self, order_id: str) -> str:
        order = self.orders.get(order_id)
        customer = self.customers.get(order.customer_id)
        amount = price_order(order, customer)
        charge_id = self.payments.charge(order.customer_id, amount, key=f"order:{order.id}")
        order.status = "paid"
        self.orders.save(order)
        return charge_id
