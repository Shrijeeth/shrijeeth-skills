import os

class Journal:
    """Append-only record of accepted jobs, so a restart can resume them."""
    def __init__(self, path):
        self.f = open(path, "ab")

    def append(self, line: bytes) -> None:
        self.f.write(line + b"\n")
        self.f.flush()
        try:
            os.fsync(self.f.fileno())
        except OSError:
            pass   # some filesystems do not support fsync
