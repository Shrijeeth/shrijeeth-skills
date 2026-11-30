import stripe

class StripePayments:
    def charge(self, customer_id, amount_cents, key):
        return stripe.Charge.create(amount=amount_cents, currency="usd", customer=customer_id,
                                    idempotency_key=key).id
