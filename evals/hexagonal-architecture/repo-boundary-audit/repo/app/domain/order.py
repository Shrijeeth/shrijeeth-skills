from dataclasses import dataclass, field
from typing import List

@dataclass
class Line:
    sku: str
    qty: int
    unit_cents: int

@dataclass
class Order:
    id: str
    customer_id: str
    lines: List[Line] = field(default_factory=list)
    status: str = "open"

    def total_cents(self) -> int:
        return sum(l.qty * l.unit_cents for l in self.lines)
