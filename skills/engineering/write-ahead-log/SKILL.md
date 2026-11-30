---
name: write-ahead-log
description: Design, review, or retrofit crash safety with write-ahead logging and checkpointing. Use when the user is writing or reviewing code that must not lose or corrupt data on a crash or power loss (logs, journals, state files, atomic file replacement, fsync, recovery or replay), is tuning PostgreSQL, SQLite, MySQL or Redis durability or checkpoint settings, or needs jobs, consumers or stream processors to checkpoint progress and resume.
---

# Write-ahead log and checkpointing

Record each change durably in an append-only log **before** applying it, and acknowledge it only after the log record is flushed. After a crash, replay the log. Checkpoint periodically: make state durable at a known log position, then delete log nobody needs any more.

Background, vocabulary and history for humans: [docs/engineering/write-ahead-log](https://github.com/Shrijeeth/shrijeeth-skills/tree/main/docs/engineering/write-ahead-log).

**First, avoid building one.** Use SQLite (WAL mode), PostgreSQL, an embedded key-value store or a log service when one fits. Moving a hand-rolled state file into SQLite is often the cheapest durability fix, legacy code included. Build your own only when nothing fits, following [DESIGN.md](DESIGN.md) and starting from `scripts/reference_wal.py`.

## Rules, and the mistake each prevents

1. **Log first, apply second.** No change reaches data that others can read before its log record is written.
2. **Durable before acknowledged.** Flush (fsync) before saying "committed". If you acknowledge earlier, document the loss window.
3. **Frame every record:** length, LSN, checksum, payload. *Prevents:* replaying garbage from a torn write.
4. **On recovery, truncate a bad tail but fail on damage before it.** An incomplete last record was never acknowledged. A bad record earlier means acknowledged data is missing: stop, do not skip it.
5. **Make replay idempotent.** Store the last applied LSN with the state, and skip records at or below it.
6. **A failed fsync is fatal; never retry it.** After a write-back failure the kernel may have dropped the data, so a retry can falsely succeed. Stop, restart and recover. PostgreSQL panics for this reason.
7. **Fsync the parent directory after create, rename or delete.** *Prevents:* a new log segment or renamed file vanishing after a crash.
8. **Replace files atomically:** write a temp file, fsync it, rename it over the target, fsync the directory. *Prevents:* empty or half-written files after a crash.
9. **Checkpoint atomically, then truncate below the low-water mark.** The low-water mark is the minimum over every consumer: recovery, replicas, archivers, readers. Alert when it stalls, or the log fills the disk.
10. **Know the storage.** Volatile write caches, drives that ignore flushes, and macOS `fsync` (use `F_FULLFSYNC`, falling back to `fsync` only when it is unsupported, never after an I/O error) decide whether "durable" is true ([DURABILITY.md](DURABILITY.md)).

Do not trade correctness for speed: `fsync=off` can corrupt data. A loss-only trade such as asynchronous commit is acceptable when it is documented.

## Workflows

**A. Design a log.** Confirm no existing store fits. Define the record and why applying it twice is safe. Pick the flush policy per operation. Specify recovery and checkpointing ([DESIGN.md](DESIGN.md)). Test with crash injection: cut the log at every byte, flip bits, fail fsync, kill the process mid-write.

**B. Retrofit existing code.** Follow [LEGACY.md](LEGACY.md):
1. Inventory where state is written, and run the lint with a baseline.
2. Fix ignored fsync errors and in-place overwrites of important files first.
3. Move multi-step updates into an embedded database or behind a journal.
4. Add crash tests around each change.

**C. Review.** Run the lint. Trace one write end to end against rules 1 to 10: when is the caller told it is done, and what is flushed by then? Then read recovery as carefully as the write path.

**D. Tune a database, or checkpoint jobs, consumers and stream processors.** See [CHECKPOINTING.md](CHECKPOINTING.md). For jobs: record progress only after the work is durable, and keep work idempotent. For consumers: commit offsets after processing (at-least-once) or in the same transaction as the result.

## Scripts

Both need Python 3.8+ and the standard library only.

- **`scripts/durability_lint.py`** finds ignored fsync errors, rename without fsync, missing directory fsync, and in-place writes of state files. It covers Python, Go, JS/TS, Rust, C/C++ and Java/Kotlin. It also finds relaxed durability settings for PostgreSQL, SQLite, MySQL and Redis. Test files are skipped unless you pass `--include-tests`. It is heuristic, so confirm each finding.

  ```bash
  python3 <skill-dir>/scripts/durability_lint.py --root .
  python3 <skill-dir>/scripts/durability_lint.py --root . --write-baseline durability-baseline.json   # once, existing code
  python3 <skill-dir>/scripts/durability_lint.py --root . --baseline durability-baseline.json --fail-on violation
  ```

- **`scripts/reference_wal.py`** is a small tested WAL with checkpoints and an example key-value store, for reading and porting. `python3 reference_wal.py selftest` cuts the log at every byte offset and checks recovery.

Without Python, use rules 1 to 10 as a manual checklist.

## Reference files

- [DESIGN.md](DESIGN.md): record format, flush policies, recovery algorithm, segments, checkpoints, crash testing.
- [DURABILITY.md](DURABILITY.md): what fsync, rename, caches and drives guarantee; torn pages; fsync failure.
- [CHECKPOINTING.md](CHECKPOINTING.md): PostgreSQL and SQLite tuning; jobs, consumers, stream processors, event sourcing.
- [LEGACY.md](LEGACY.md): retrofitting crash safety into existing systems.
