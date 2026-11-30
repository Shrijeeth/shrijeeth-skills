from adapters.db.orders import SqlOrderRepository
from adapters.payments.stripe_payments import StripePayments
from adapters.http.routes import app, register
from app.services.checkout import Checkout

def build(session, customers):
    register(Checkout(SqlOrderRepository(session), StripePayments(), customers))
    return app
