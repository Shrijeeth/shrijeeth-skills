from dataclasses import dataclass

@dataclass
class Customer:
    id: str
    tier: str
    region: str
