---
name: write-ahead-log
description: Design, review, or retrofit crash safety with write-ahead logging (WAL) and checkpointing. Use when the user is building or reviewing a log, journal, commit log, event log or append-only file; needs data to survive crashes or power loss; asks about fsync, durability, atomic file writes, torn writes, recovery, replay, or LSNs; is tuning PostgreSQL, SQLite, MySQL or Redis durability and checkpoint settings; or wants long-running jobs, consumers or stream processors to checkpoint progress and resume after failure.
---

# Write-ahead log and checkpointing

**The rule.** Record a change in a log on stable storage *before* applying it to the real data, and tell no one it is committed until that log record is durable. After a crash, replay the log to redo what was lost from memory. Wikipedia: changes "are first recorded in the log, which must be written to stable storage, before the changes are written to the database." PostgreSQL states the same invariant: data files are written "only after those changes have been logged."

**Why it works.** Appending to one log and flushing it is much cheaper than flushing every changed data page. PostgreSQL: "only the WAL file needs to be flushed to disk to guarantee that a transaction is committed", and one flush can commit many transactions at once.

**Checkpointing** keeps the log bounded. Periodically, make the real data (or a snapshot of state) durable, record the log position it reflects, and discard log records nobody needs any more. PostgreSQL flushes all dirty pages and writes a checkpoint record. Recovery starts from the latest checkpoint's redo point, and older segments are recycled.

The same idea appears at every level: database WALs, file system journals (Wikipedia: "Modern file systems typically use a variant of WAL"), consensus logs, message logs, event sourcing with snapshots, and stream processors that checkpoint state together with input offsets.

## First decision: do not build one if you can avoid it

Correct durability on real file systems is hard. Pillai et al. (OSDI 2014) found "60 vulnerabilities" in eleven widely used systems, and Dan Luu's survey of the research recommends using a database instead of raw system calls. In order of preference:

1. **Use a store that already has a WAL**: SQLite (WAL mode), PostgreSQL, an embedded KV store such as RocksDB or LMDB, or a log service such as Kafka.
2. **Use a library** that implements a log or consensus log in your language.
3. **Build your own** only when neither fits. Then follow [DESIGN.md](DESIGN.md) and start from `scripts/reference_wal.py`.

This applies to legacy systems too. Moving a hand-rolled state file into SQLite is often the cheapest durability fix there is.

## Vocabulary

- **Log record**: one change, appended to the log. Carries an **LSN** (log sequence number), a monotonically increasing position, and a checksum.
- **Durable**: flushed through every volatile cache to storage that survives power loss. A `write()` that returned is *not* durable.
- **Commit point**: the moment a change's log record is durable. Acknowledge only after it.
- **Redo / undo**: replaying changes forward to restore committed work, or reversing changes of uncommitted work. Wikipedia: logs usually store both. PostgreSQL recovery is redo-only.
- **Checkpoint**: a durable snapshot of state, plus the LSN it reflects, after which older log records are not needed for recovery.
- **Low-water mark**: the oldest LSN anyone still needs (recovery, replicas, archivers, readers). Log before it can be deleted (Unmesh Joshi, _Patterns of Distributed Systems_).
- **Segment**: one file of a log split into several, so old parts can be deleted whole (Joshi's Segmented Log).
- **Torn write**: a write cut short by a crash, leaving part old and part new data, or garbage.
- **Group commit**: one flush covering several commits.

## The rules

1. **Log first, apply second.** No change reaches the data (pages, files, in-memory state that others can read) before its log record is written.
2. **Durable before acknowledged.** Tell the caller "committed" only after the log record is flushed to stable storage. If you acknowledge earlier, document the loss window (as PostgreSQL does for `synchronous_commit=off`).
3. **Frame and checksum every record.** Length, LSN, checksum, payload. Recovery must detect torn and garbled records. PostgreSQL protects every WAL record with CRC-32C.
4. **Torn tail: truncate. Damage before the tail: stop.** A bad record at the end of the newest segment is an incomplete write that was never acknowledged, so drop it. A bad record anywhere earlier means lost acknowledged data: fail loudly instead of skipping it.
5. **Make replay idempotent.** Each piece of state remembers the LSN it reflects, and replay skips records at or below it. ARIES compares each page's sequence number with the record's for the same reason.
6. **A failed fsync is fatal.** Do not retry and continue: after a write-back failure the kernel may have discarded the data, and a retry can report success. Stop, restart, and recover from the log. PostgreSQL panics by default for this reason (`data_sync_retry=off`).
7. **Directories are data too.** After creating, renaming or deleting a file, fsync the parent directory. Otherwise the new log segment, or a renamed checkpoint, may not exist after a crash.
8. **Checkpoint atomically, then truncate.** Write the checkpoint to a temp file, fsync it, rename it into place, fsync the directory. Only then delete log segments below the low-water mark.
9. **The low-water mark is the minimum over every consumer.** Recovery, replicas, archivers, change-data-capture readers. Each one holding it back makes the log grow: PostgreSQL's stalled archivers and replication slots, SQLite's long-running readers.
10. **Know what your storage really guarantees.** Volatile drive and controller caches, drives that ignore flush commands, and platform fsync quirks (on macOS, `fsync` may not reach the disk; use `F_FULLFSYNC`) decide whether "durable" is true. See [DURABILITY.md](DURABILITY.md).

## Workflows

Pick the one that matches the request.

### A. Designing a log for a new component

1. Confirm you cannot use an existing store (above).
2. Define the record: what one change is, how it is applied, and why applying it twice is safe.
3. Pick the flush policy per operation: every commit, group commit, or on an interval with a documented loss window.
4. Specify recovery: load the latest checkpoint, verify it, replay records after its LSN, truncate a torn tail, and fail on earlier damage.
5. Specify checkpointing: when (time, log size, record count), how state is snapshotted consistently, and how the low-water mark is computed.
6. Test it with crash injection: cut the log at every byte, flip bits, kill the process mid-write, and fail fsync on purpose. `reference_wal.py selftest` shows the cut test.

Details: [DESIGN.md](DESIGN.md).

### B. Making existing code crash-safe

Follow [LEGACY.md](LEGACY.md): inventory where state is written, run the lint with a baseline, fix the riskiest writes first (in-place overwrites of important files, ignored fsync errors), then add a journal or move state into an embedded database where multi-step updates must be atomic. Pin behaviour with crash tests before and after each change.

### C. Reviewing durability code

1. Run `scripts/durability_lint.py` for the mechanical findings.
2. Trace one write end to end and check rules 1 to 10 by hand. When is the caller told it is done? What is flushed by then? What happens if the process dies on each line? What if fsync fails?
3. Read recovery as carefully as the write path: torn tail, mid-log corruption, missing checkpoint, a log that does not cover the checkpoint.
4. Report each finding with the rule broken and the loss or corruption it allows.

### D. Tuning a database's WAL and checkpoints

[CHECKPOINTING.md](CHECKPOINTING.md) covers the trade-offs: checkpoint frequency against recovery time and I/O, asynchronous commit against a bounded loss window, and SQLite checkpoint modes and reader starvation. Never trade correctness for speed (`fsync=off`) when a loss-only trade (`synchronous_commit=off`) would do.

### E. Checkpointing jobs, consumers and stream processors

Long batch jobs, queue consumers and stream processors need the same discipline at application level: make the effects of work durable, then record progress (offset, cursor, last processed ID) atomically, and make reprocessing after a restart safe. See [CHECKPOINTING.md](CHECKPOINTING.md).

## Scripts

Both live in this skill's `scripts/` folder. They need Python 3.8+ and the standard library only.

**`durability_lint.py`** finds code and configuration that risk loss or corruption:
- **Code:** fsync errors ignored; rename without fsync; no directory fsync; state files overwritten in place. Covers Python, Go, JS/TS, Rust, C/C++, Java/Kotlin.
- **Config:** durability turned off or relaxed in PostgreSQL, SQLite, MySQL/InnoDB and Redis, whether set in config files or in code.

```bash
python3 <skill-dir>/scripts/durability_lint.py --root .
python3 <skill-dir>/scripts/durability_lint.py --root . --write-baseline durability-baseline.json   # once, existing code
python3 <skill-dir>/scripts/durability_lint.py --root . --baseline durability-baseline.json --fail-on violation
```

- Test files are skipped unless you pass `--include-tests`, because they often hold unsafe examples on purpose. Build and vendor directories are skipped unless you pass `--no-default-skip`.
- It is heuristic. It reads files, not the running system or the storage hardware, so confirm each finding. Without Python, use rules 1 to 10 as a manual checklist.

**`reference_wal.py`** is a small reference log for when you must build one. It covers framing with CRC, fsync of the file and directory, `F_FULLFSYNC` on macOS, torn-tail truncation, fatal mid-log corruption, a log that refuses writes after a failed fsync, segments, group commit, atomic checkpoints, low-water-mark truncation, and idempotent replay, plus an example key-value store. Run `python3 reference_wal.py selftest` to see recovery checked at every byte offset of a cut log. It is single-process and single-writer, and is meant to be read and ported, not used as a production database.

## Reference files

- [DESIGN.md](DESIGN.md): record format, flush policies, recovery algorithm, idempotent replay, segments, checkpoints, low-water marks, and how to test crash safety.
- [DURABILITY.md](DURABILITY.md): what fsync, rename, caches and drives really guarantee; torn pages; checksums; fsync failure.
- [CHECKPOINTING.md](CHECKPOINTING.md): database checkpoint tuning (PostgreSQL, SQLite), application and stream checkpointing, coordinated checkpoints.
- [LEGACY.md](LEGACY.md): retrofitting crash safety into existing systems.
- [REFERENCES.md](REFERENCES.md): sources.
