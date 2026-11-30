---
name: write-ahead-log-checkpoint-truncate-review
tags: [write-ahead-log]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Review our checkpoint routine. It runs every 10 minutes on the primary. A follower streams log segments from
the primary's log directory to stay in sync.

```python
def checkpoint(self):
    lsn = self.last_applied_lsn
    with open(self.dir / "snapshot.json", "w") as f:
        json.dump({"lsn": lsn, "state": self.state}, f)
    for seg in sorted(self.dir.glob("*.log")):
        if segment_last_lsn(seg) <= lsn:
            seg.unlink()
```
