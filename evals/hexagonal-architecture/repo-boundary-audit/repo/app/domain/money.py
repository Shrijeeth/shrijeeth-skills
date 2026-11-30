def apply_percent(cents: int, percent: float) -> int:
    return int(round(cents * (1 + percent / 100)))
