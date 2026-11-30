# Designing a write-ahead log

Use this when you must build a log yourself. `scripts/reference_wal.py` implements every point below and is tested for each. Points from a source say so; the rest is this skill's engineering guidance.

## Records

```
+-----------+-----------+-----------+------------------+
| length u32| LSN u64   | CRC u32   | payload (length) |
+-----------+-----------+-----------+------------------+
CRC covers length, LSN and payload.
```

- **Length first**, so a reader knows where the record ends without parsing the payload.
- **LSN in every record**, so recovery can detect a gap or a stale record (a reused file region that still holds an old record) and replay can be idempotent.
- **Checksum over header and payload.** Without it, a torn write or reordered metadata can leave garbage that parses. Dan Luu shows this happens under ext3 `data=writeback`. PostgreSQL uses CRC-32C on every WAL record; `zlib.crc32` (plain CRC-32) is adequate for detecting torn writes.
- **Version the payload format**, or add a record type field, so old logs can still be replayed after an upgrade.
- **Log intent, not side effects.** A record describes a change that can be applied deterministically (set key K to V, debit account A by 10 at LSN n), not "call the payment API". External side effects need their own idempotency (see [CHECKPOINTING.md](CHECKPOINTING.md)).

## Writing and flushing

| Policy | Commit latency | Loss on crash | Example |
|---|---|---|---|
| fsync every commit | highest | none of the acknowledged commits | PostgreSQL default, SQLite `synchronous=FULL` |
| Group commit: one fsync for many concurrent commits | lower per commit under load | none | PostgreSQL's `commit_delay` and natural grouping; `append_batch` in the reference |
| Flush on an interval, acknowledge before the flush | lowest | everything since the last flush | PostgreSQL `synchronous_commit=off` (bounded at three times `wal_writer_delay`); Redis `appendfsync everysec` |
| Never fsync, leave it to the OS | lowest | unbounded, possibly corruption | avoid |

- Choose per operation where you can. PostgreSQL lets `synchronous_commit` vary per transaction.
- A loss window is acceptable only if it is documented and the data allows it. PostgreSQL's docs say a bank would not use asynchronous commit for an ATM cash dispensing record.
- Asynchronous commit loses recent data but stays consistent ("data loss, not data corruption"), because replay stops at the last flushed record in order. Turning fsync off entirely can corrupt. Keep that distinction in your own design.

## Recovery

```
load checkpoint (verify its checksum)        -> state, checkpoint_lsn
check the log covers checkpoint_lsn + 1 onward, else fail
for each segment in order:
    for each record:
        if length, LSN continuity or CRC is wrong:
            if this is the newest segment: truncate here, fsync, stop   (torn tail)
            else: fail with "corrupt log"                               (lost acknowledged data)
        if record.lsn > checkpoint_lsn: apply(record)
```

- **Truncate the torn tail.** The write never completed, so it was never acknowledged, and dropping it is correct. Truncate it, rather than just skip it, so new appends do not land after garbage.
- **Never skip a bad record in the middle.** Later records may depend on it. Stop and ask for repair: restore from a replica or backup.
- **Check coverage.** If the oldest log record is newer than the checkpoint's LSN + 1, or the log ends before the checkpoint, records are missing. Appending would reuse LSNs that replay then skips.
- **Redo-only or undo/redo.** Redo-only is simplest when uncommitted changes that reach the data are harmless or absent. PostgreSQL's recovery is redo-only: its multi-version storage leaves uncommitted rows invisible, so they need no undo. In-memory state rebuilt from the log also needs no undo. If uncommitted changes can reach the data and would be visible (a "steal" policy, in ARIES terms), recovery must also undo them. ARIES: analysis, then redo (repeating history), then undo, logging the undo work itself with compensation records so a crash during recovery is safe.

## Idempotent replay

Replay may run more than once (a crash during recovery), and a checkpoint may already contain some replayed records.

- Store the last applied LSN with the state. For a page-based store, put it in each page header. Apply a record only when its LSN is greater.
- Or make every operation naturally idempotent: set rather than increment, upsert by ID.

## Segments and truncation

- Roll to a new segment file at a size limit (Joshi: "Log files are rolled after a specified size limit"). Name it by its first LSN, so ordering and lookup are trivial.
- Create the new segment, fsync it, and fsync the directory *before* writing acknowledged records into it.
- Delete whole segments whose last LSN is below the low-water mark. Never delete the active segment.
- Compute the low-water mark as the minimum over every consumer: the latest checkpoint LSN + 1, replica positions, archivers, change-data-capture readers. Give stalled consumers an alarm and a limit, or they will fill the disk.

## Checkpoints

- **Sharp checkpoint:** pause writes, snapshot state, record the LSN, resume. Simple and consistent, but writes stall.
- **Fuzzy checkpoint:** snapshot while writes continue, recording where it started. Recovery replays from that start, so changes made during the snapshot are redone. ARIES records a begin marker, then the checkpoint, so analysis need not scan the whole log. PostgreSQL spreads checkpoint writes over the interval (`checkpoint_completion_target`).
- **Publish atomically:** temp file, fsync, rename, fsync the directory, then truncate the log. A crash at any point leaves either the old checkpoint plus the full log, or the new one plus enough log.
- **Frequency trade-off:** frequent checkpoints shorten recovery but cost I/O (and in PostgreSQL extra WAL from full-page images). Rare checkpoints are cheaper but recover more slowly and keep more log. See [CHECKPOINTING.md](CHECKPOINTING.md).

## Testing crash safety

A log is correct only if recovery is. Test these:

1. **Cut test:** cut the newest segment at every byte offset. Recovery must return a prefix of the committed records and lose nothing that was checkpointed (`reference_wal.py selftest`).
2. **Bit flips:** in the tail, recovery drops only the damaged record. Before the tail, it fails loudly.
3. **fsync failure:** inject an error. The log must refuse further writes until restart.
4. **Kill tests:** `kill -9` the process in a loop under load, restart, and check every acknowledged write is present.
5. **Power-loss tests:** run on a VM or device whose power you can cut, with the real storage stack. Process kills do not lose the OS page cache, so they cannot catch missing fsyncs. PostgreSQL's docs point to `diskchecker.pl` for testing whether storage honours flushes.
6. **Missing pieces:** delete the checkpoint, delete the log, and corrupt the checkpoint. Each must be detected, not silently start empty.
