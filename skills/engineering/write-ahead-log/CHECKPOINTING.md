# Checkpointing

A checkpoint makes state durable at a known log position, so recovery can start there and older log can go. This file covers database checkpoints and the same idea in jobs, consumers and stream processors.

## Database checkpoints

### PostgreSQL

- **What it does:** "all dirty data pages are flushed to disk and a special checkpoint record is written to the WAL file." Recovery reads the latest checkpoint record to find the **redo point** and replays from there. Earlier WAL segments "can be recycled or removed."
- **When:** every `checkpoint_timeout` or when `max_wal_size` is about to be exceeded, whichever comes first. The defaults are 5 minutes and 1 GB. `CHECKPOINT` forces one.
- **Trade-off:** more frequent checkpoints give "faster after-crash recovery, since less work will need to be redone," but cost I/O. With `full_page_writes` on, the first change to each page after a checkpoint logs the whole page, so frequent checkpoints also grow WAL volume. "Checkpoints are fairly expensive."
- **Spreading I/O:** `checkpoint_completion_target` (default 0.9) spreads writes across the interval. Prolonging checkpoints keeps more WAL around and lengthens recovery. The docs advise lowering `checkpoint_timeout` rather than this setting.
- **WAL that will not go away:** WAL archiving keeps segments until they are archived, and replication slots keep them until consumed. A stalled archiver or slot makes `pg_wal` grow. `max_wal_size` "is never a hard limit."
- **Commit durability:** `synchronous_commit=off` risks losing recent commits (at most about three times `wal_writer_delay`) but not corruption. `fsync=off` risks corruption and should not be used for data you keep.

### SQLite (WAL mode)

- A checkpoint moves pages from the `-wal` file back into the database. By default it runs automatically when the WAL reaches 1000 pages, and when the last connection closes.
- Checkpoint modes: PASSIVE (the default, never blocks), FULL and RESTART (try harder, may wait for readers), and TRUNCATE (resets the WAL file to zero bytes).
- **Reader starvation:** a checkpoint cannot copy past what an active reader is using. With constantly overlapping readers, no checkpoint completes and "the WAL file will grow without bound." Leave gaps between readers, or run RESTART or TRUNCATE checkpoints, which may block readers.
- **Order:** "The WAL must be synced to persistent storage prior to moving content from the WAL into the database and the database file must be synced prior to resetting the WAL."
- **Durability:** with `synchronous=FULL`, every commit syncs the WAL. With `NORMAL`, only checkpoints sync, so recent transactions "might rollback following a power failure or hard reset" but stay consistent.
- **Trade-off:** frequent checkpoints favour reads, rare ones favour writes.
- **Limits:** all processes must be on one host, so not on a network file system.

### Tuning checklist

1. Measure how long crash recovery takes and how much the business can tolerate.
2. Measure checkpoint I/O spikes and their effect on latency.
3. Set the checkpoint interval and size from those two numbers, not the other way round.
4. Alert on WAL growth, which means a stalled archiver, replica, slot or long reader.
5. Decide per workload whether a bounded loss window (asynchronous commit) is acceptable. Never disable fsync for data you keep.

## Application checkpointing

Wikipedia defines checkpointing as "saving a snapshot of an application's state, so that it can restart from that point." The same rules as a database apply.

### Batch jobs

- Record progress (the last processed ID, file or page) only *after* the work up to that point is durable. Otherwise a restart skips unfinished work.
- Make each unit of work idempotent: upserts, unique keys, or "already done" checks. A crash between doing the work and recording progress redoes the work.
- Store the checkpoint atomically (temp file, fsync, rename, fsync the directory) or in the same database transaction as the results. The same transaction is best, because then the work and the progress commit together.
- Wikipedia notes checkpointing is expensive, so batch systems traditionally checkpoint every N records, not every record. Choose N from how much rework a restart may cost.

### Queue consumers and logs (Kafka and similar)

- Commit the consumer offset after the processing result is durable: at-least-once delivery. Make processing idempotent, or deduplicate by message ID.
- Committing the offset before processing is at-most-once: a crash loses messages.
- For exactly-once effects, store the offset in the same transaction as the result, or use the platform's transactional features.

### Stream processors (Flink and similar)

Flink's documentation (read here only as a summary, so check the current docs for details) describes asynchronous barrier snapshotting: barriers flow with the data, each operator snapshots its state when the barrier passes, and every checkpoint records the source positions (such as Kafka offsets). On failure, the job restores the latest completed checkpoint and replays from those positions, which requires a rewindable source. Aligning barriers across inputs gives exactly-once state. Skipping alignment gives at-least-once.

### Event sourcing

The event log is the WAL, and a snapshot is a checkpoint: store the state together with the last event number it includes, rebuild by loading the snapshot and applying later events, and keep events the snapshot does not cover.

## Coordinated checkpoints across processes

Wikipedia: when several processes checkpoint independently, their checkpoints may not form a consistent whole, because one process may have recorded receiving a message that the other has not recorded sending. Rolling back can then cascade (the "domino effect"). Coordinate them instead: a coordinated protocol (two-phase commit, or barrier-based snapshots as in Flink), or one shared log that all processes read positions from.
