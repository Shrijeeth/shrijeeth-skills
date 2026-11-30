import requests
API = "https://tenants.internal/api"

class Tenant:
    def __init__(self, id): self.id = id

def create_tenant(account_id, region):
    r = requests.post(f"{API}/tenants", json={"account": account_id, "region": region}, timeout=30)
    r.raise_for_status()
    return Tenant(r.json()["id"])
