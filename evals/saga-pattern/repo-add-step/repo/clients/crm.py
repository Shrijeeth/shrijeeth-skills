import requests
API = "https://crm.internal/api"

class Account:
    def __init__(self, id): self.id = id

def create_account(name, email):
    r = requests.post(f"{API}/accounts", json={"name": name, "email": email}, timeout=10)
    r.raise_for_status()
    return Account(r.json()["id"])

def delete_account(account_id):
    requests.delete(f"{API}/accounts/{account_id}", timeout=10).raise_for_status()
