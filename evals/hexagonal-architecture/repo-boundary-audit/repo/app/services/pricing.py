from app.domain.money import apply_percent

VAT = {"EU": 20.0, "UK": 20.0, "US": 0.0}

def price_order(order, customer) -> int:
    total = order.total_cents()
    if customer.tier == "gold":
        total = apply_percent(total, -10)
    return apply_percent(total, VAT.get(customer.region, 0.0))
