# What "durable" really requires

A WAL is only as durable as the storage stack under it. This file covers what the operating system, file system and hardware actually guarantee. Each claim names its source.

## The layers between write() and the platter

PostgreSQL's reliability chapter lists them: the OS buffer cache, then the disk controller cache, then the drive cache. Data must reach "a nonvolatile area that is safe from power loss, operating system failure, and hardware failure."

- `write()` returning means the data is in the OS page cache. A power loss, or a kernel crash, loses it.
- `fsync()` asks the OS to push the file's data and metadata to the device and the device to flush its cache. Whether it succeeds depends on the layers below.
- **Volatile write caches.** "Consumer-grade IDE and SATA drives are particularly likely to have write-back caches," and "many solid-state drives (SSD) also have volatile write-back caches" (PostgreSQL). Disk controller caches are volatile unless battery-backed.
- **Drives that ignore flushes.** "If you use SSDs, be aware that many of these do not honor cache flush commands by default" (PostgreSQL). Dan Luu also notes some disks ignore flush commands.
- **Platform quirks.** Dan Luu: "OS X and some versions of ext3 have an fsync that doesn't really flush to disk." On macOS, use `fcntl(fd, F_FULLFSYNC)`. PostgreSQL's equivalent is `wal_sync_method = fsync_writethrough`.
- **What to do:** use storage with power-loss protection or battery-backed caches, disable volatile write caching where it cannot be made safe, and test. PostgreSQL ships `pg_test_fsync` and points to `diskchecker.pl`.

## fsync failure

LWN's 2018 report on PostgreSQL ("fsyncgate") showed what goes wrong. After a failed write-back, Linux file systems usually discard the affected pages and mark them clean, so a later fsync can succeed even though the data never reached disk. Errors can also be consumed by background writeback or by another process, so the caller may never see them.

PostgreSQL's response, in its documentation: with `data_sync_retry` off (the default), it "will raise a PANIC-level error on failure to flush modified data files," because "the second attempt may be reported as successful, when in fact the data has been lost." Recovery then replays from the WAL.

**For your own log:** treat any fsync error as fatal for that log. Stop accepting writes, crash or restart, and recover from the last good state. `reference_wal.py` marks the log failed and refuses further appends.

## Files, directories, and rename

From Dan Luu's "Files are hard" and the research it summarizes:

- **Appends are not atomic.** LevelDB, Mercurial and HSQLDB had corruption bugs from "assuming appends are atomic." Hence the length and checksum framing.
- **Operations are not ordered across system calls.** Without fsync between them, a later write can reach disk before an earlier one. "Incorrectly assuming ordering between syscalls" was the most common bug class.
- **A new file needs its directory fsynced.** "The log is never created unless we issue an fsync to the parent directory." The same holds for rename and unlink.
- **rename is atomic in normal operation, not across crashes.** POSIX makes rename atomic only in normal operation, "not to crashes."

The safe recipe for replacing a file:

```
write new contents to a temp file in the same directory
fsync(temp file)
rename(temp file, target)
fsync(directory)
```

The safe recipe for a log, from Dan Luu's undo-log example: write the log record, fsync the log, fsync the directory if the log file is new, then write the data in place, fsync the data, and only then retire the log record.

## Torn pages

A crash in the middle of a multi-sector write can leave a page half old and half new. PostgreSQL writes 8 kB pages over 512-byte sectors. Its fix: "PostgreSQL periodically writes full page images to permanent WAL storage *before* modifying the actual page on disk". The first change to each page after a checkpoint logs the whole page, so recovery can restore it. `full_page_writes` may be turned off only when the file system prevents partial writes (the docs cite ZFS).

For your own design: if you update fixed-size pages in place, either log full page images before the first change after each checkpoint, or use copy-on-write pages. In an append-only log, framing and checksums are enough.

## Checksums and memory

- PostgreSQL checksums data pages by default and every WAL record (CRC-32C), but not some internal structures or temporary files.
- PostgreSQL requires ECC memory (or better) and notes that correctable memory errors are not protected against. Checksums catch corruption on disk, not bad RAM writing bad data.
- Dan Luu: "checksum your data since you will get silent errors and corruption." He cites 5 to 20% of disks having at least one error over two years.

## File systems that already journal

Journaling file systems use WAL for their own metadata. That protects the file system's structure, not your application's multi-file updates. PostgreSQL notes that a journaled file system is not needed for its data files, because the WAL already restores them. Do not assume the file system's journal makes your writes atomic or ordered. Pillai et al. found that persistence properties "vary widely among six popular Linux file systems."
