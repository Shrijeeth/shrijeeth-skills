import json, os

STATE = os.path.join(os.path.dirname(__file__), "..", "state", "jobs.json")

def load():
    try:
        with open(STATE) as f:
            return json.load(f)
    except FileNotFoundError:
        return {"done": []}

def save(state):
    with open(STATE, "w") as f:
        json.dump(state, f)
