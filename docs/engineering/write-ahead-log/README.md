# Write-ahead logging and checkpointing

A guide for people. The agent skill lives in [skills/engineering/write-ahead-log](../../../skills/engineering/write-ahead-log/SKILL.md), with its rules, durability lint and reference implementation. This page explains the ideas.

## The idea

A write-ahead log (WAL) records a change in an append-only log on stable storage *before* the change is applied to the real data. Nothing is reported as committed until its log record is durable. After a crash, the system replays the log to redo the work that was lost from memory. Wikipedia: changes "are first recorded in the log, which must be written to stable storage, before the changes are written to the database."

Why it is fast: appending to one log and flushing it is much cheaper than flushing every changed data page. PostgreSQL: "only the WAL file needs to be flushed to disk to guarantee that a transaction is committed". One flush can commit many transactions at once (group commit).

```
write request ──> append record to log ──> fsync log ──> "committed" ──> apply to data (later)
                                                                          │
crash ──> restart ──> load last checkpoint ──> replay log records after it ┘
```

## Checkpoints

Without help, the log grows forever and recovery replays all of it. A **checkpoint** makes the real data (or a snapshot of state) durable at a known log position, so recovery starts there and older log can be deleted. PostgreSQL flushes all dirty pages and writes a checkpoint record; recovery starts from that record's redo point. Checkpoints trade I/O now against recovery time later.

## Vocabulary

| Term | Meaning |
|---|---|
| Log record | One change appended to the log, with a sequence number and a checksum. |
| LSN | Log sequence number: a record's position, always increasing. |
| Durable | Flushed through every volatile cache to storage that survives power loss. A `write()` that returned is not durable. |
| Commit point | The moment a change's log record is durable. |
| Redo / undo | Replaying changes forward to restore committed work, or reversing uncommitted work. |
| Checkpoint | A durable snapshot plus the LSN it reflects. |
| Low-water mark | The oldest LSN anyone still needs. Log before it can be deleted (Unmesh Joshi). |
| Segment | One file of a log split into several, so old parts are deleted whole. |
| Torn write | A write cut short by a crash, leaving part old and part new data. |
| Group commit | One flush covering several commits. |

## Where you meet it

- **Databases:** PostgreSQL's WAL, SQLite's WAL mode, MySQL's InnoDB redo log.
- **File systems:** journaling. Wikipedia: "Modern file systems typically use a variant of WAL", at least for metadata.
- **Distributed systems:** consensus and replication logs, and Kafka's commit log.
- **Applications:** event sourcing (events plus snapshots), job queues, and stream processors that checkpoint state together with input offsets.

## Background: ARIES

ARIES (IBM, 1992) is the classic recovery algorithm built on WAL. Its three principles, per Wikipedia, are write-ahead logging, repeating history during redo, and logging the changes made during undo. Recovery runs in three phases: analysis, redo, then undo. Most database recovery code descends from it.

## Why durability is harder than it looks

- `fsync` may not reach the disk: volatile drive caches, drives that ignore flush commands, and macOS needing `F_FULLFSYNC`.
- After a failed `fsync`, Linux may have already dropped the data, so retrying can falsely report success ("fsyncgate", 2018). PostgreSQL now panics instead.
- Creating or renaming a file is durable only after its directory is fsynced, and rename is not atomic across crashes.
- Research found 60 crash-consistency bugs in eleven widely used systems (Pillai et al., OSDI 2014).

That is why the skill's first advice is to use an existing store (SQLite, PostgreSQL, an embedded key-value store) before writing your own log.

## Further reading

- [REFERENCES.md](REFERENCES.md): the sources, and how fully each was read.
