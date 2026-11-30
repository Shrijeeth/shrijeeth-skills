from typing import Protocol

class Notifier(Protocol):
    def order_paid(self, order_id: str) -> None: ...
