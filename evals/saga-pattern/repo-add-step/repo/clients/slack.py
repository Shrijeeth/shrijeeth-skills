import requests
API = "https://slack.com/api"
TOKEN = "set-by-env"

def create_channel(name: str) -> str:
    r = requests.post(f"{API}/conversations.create", json={"name": name},
                      headers={"Authorization": f"Bearer {TOKEN}"}, timeout=10)
    r.raise_for_status()
    return r.json()["channel"]["id"]

def archive_channel(channel_id: str) -> None:
    requests.post(f"{API}/conversations.archive", json={"channel": channel_id},
                  headers={"Authorization": f"Bearer {TOKEN}"}, timeout=10).raise_for_status()
