---
type: llm
weight: 2
focus: last_message
---

The repo contains three planted crash-safety problems:
1. batchd/state.py overwrites state/jobs.json in place (open with "w"), so a crash mid-write leaves it empty
   or truncated; it should write a temp file, fsync, rename, fsync the directory (or use the SQLite store).
2. batchd/journal.py swallows OSError from os.fsync, so a failed flush is ignored and the job is treated as
   durably recorded; an fsync failure must be fatal.
3. batchd/cache.py sets PRAGMA synchronous=OFF, so committed results can be lost or the database corrupted
   on power loss.
Pass only if the answer identifies at least 2 of the 3 with the reason each loses or corrupts data.
