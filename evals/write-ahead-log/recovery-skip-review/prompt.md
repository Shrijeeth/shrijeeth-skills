---
name: write-ahead-log-recovery-skip-review
tags: [write-ahead-log]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Review our log recovery code. We made it robust: it never crashes on a bad record.

```python
def recover(path, state):
    with open(path, "rb") as f:
        while True:
            header = f.read(12)
            if len(header) < 12:
                break
            length, crc = struct.unpack("<QI", header)
            payload = f.read(length)
            if len(payload) < length or zlib.crc32(payload) != crc:
                log.warning("skipping corrupt record at offset %d", f.tell())
                continue
            state.apply(json.loads(payload))
```

`state` is a dict-like store that is snapshotted to disk every few minutes; recovery loads the snapshot and
then runs this over the whole log.
