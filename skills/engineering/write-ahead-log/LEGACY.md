# Retrofitting crash safety into existing systems

Most data loss comes from ordinary code: a settings file rewritten in place, a job that records progress before finishing, an ignored fsync error. These are fixable one write path at a time. This is this skill's guidance, built on the sources in [DURABILITY.md](DURABILITY.md).

## 1. Inventory the writes

List every place the system persists state, and for each one record:

- what it is (config, user data, progress, cache, log), and what losing or corrupting it would cost;
- how it is written: in place, temp file plus rename, append, or a database;
- when the caller is told it is done, relative to the flush;
- whether several writes must succeed together.

Run the lint to seed the list, and record today's findings as a baseline so new code cannot add more:

```bash
python3 <skill-dir>/scripts/durability_lint.py --root . --write-baseline durability-baseline.json
python3 <skill-dir>/scripts/durability_lint.py --root . --baseline durability-baseline.json --fail-on violation
```

Run the gated form wherever checks already run: CI, a pre-commit hook, or by hand before a release.

## 2. Add a crash safety net

Before changing a write path, write a test that kills the process during it, restarts it, and checks the result is either the old state or the new state, never a mix and never empty. For a process kill, run the operation in a subprocess and send `SIGKILL` at random points. Kills do not lose the OS page cache, though. To catch missing fsyncs, test on a VM or device whose power you can cut, or inject failures at the write boundary.

## 3. Fix in order of risk

| Order | Problem | Fix |
|---|---|---|
| 1 | fsync errors ignored or swallowed | Propagate them and stop. Treat as fatal for that store (rule 6). |
| 2 | Important files overwritten in place | Temp file, fsync, rename, fsync the directory. One small helper function, used everywhere. |
| 3 | Progress recorded before the work is durable | Reorder: work, flush, then record progress; make the work idempotent. |
| 4 | Multi-file or multi-step updates that must be atomic | Move that state into SQLite or the existing database, so one transaction covers it. Or add a journal: log the intended steps, apply them, mark the record done; on restart, redo unfinished records. |
| 5 | Durability relaxed in database config | Restore safe settings, or document the accepted loss window per workload. Never keep `fsync=off` for data you keep. |
| 6 | Storage that lies about flushes | Check with the vendor tools and `diskchecker.pl`-style tests; replace or reconfigure. |

## 4. Techniques for code you cannot restructure

- **Wrap the write.** Replace direct file writes with one `atomic_write(path, data)` helper at the call sites. The callers stay the same.
- **Journal around a legacy operation.** Before a risky multi-step operation, append an intent record ("moving order 42 from A to B") with an ID, fsync it, run the old code unchanged, then append "done 42". At startup, find intents without "done" and finish or reverse them. Each step must be safe to repeat.
- **Embedded database as a drop-in.** Many "state.json" files are better as one SQLite table with `journal_mode=WAL` and `synchronous=FULL` (or `NORMAL` if losing the last commits on power loss is acceptable).
- **Shadow the new path.** Write both the old file and the new store for a while, read from the old one, and compare. Switch reads once they agree.

## 5. Systems with no tests, no staging, or one server

- Take a backup before each change, and confirm you can restore it.
- Change one write path at a time, in a quiet window.
- Verify by hand with a written checklist: kill the process during the operation, restart, check the data.
- Keep the baseline gate so the next change does not add a new unsafe write.

## 6. When to stop

Stop when every write whose loss would hurt is either atomic and flushed before acknowledgement, or has a documented, accepted loss window. Caches, derived data and anything that can be rebuilt do not need this treatment; mark them as rebuildable instead.
