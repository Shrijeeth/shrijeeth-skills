import requests
API = "https://billing.internal/api"

class Subscription:
    def __init__(self, id): self.id = id

def create_subscription(account_id, plan):
    r = requests.post(f"{API}/subscriptions", json={"account": account_id, "plan": plan}, timeout=10)
    r.raise_for_status()
    return Subscription(r.json()["id"])

def cancel_subscription(sub_id, refund=True):
    requests.post(f"{API}/subscriptions/{sub_id}/cancel", json={"refund": refund}, timeout=10).raise_for_status()
