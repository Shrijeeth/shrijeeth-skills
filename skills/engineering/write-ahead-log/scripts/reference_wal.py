#!/usr/bin/env python3
"""A small, correct reference write-ahead log with checkpoints.

Read it, copy it, or port it when you truly must build your own log. Prefer an
existing store (SQLite, PostgreSQL, an embedded KV store, Kafka) when one fits.

What it demonstrates:
- Framing: every record is length + sequence number (LSN) + CRC32 + payload.
- Durability: append -> flush -> fsync before the caller is told "committed";
  new segment files and deletions are made durable by fsyncing the directory;
  on macOS, F_FULLFSYNC is used because plain fsync may not reach the disk.
- Fail-stop on fsync errors: after a failed fsync the log refuses all further
  writes. Retrying is unsafe because the kernel may have dropped the data.
  Restart and recover instead.
- Recovery: scan forward, verify each record; a bad record at the tail of the
  newest segment is a torn write and is truncated; a bad record anywhere else
  is corruption and stops recovery loudly.
- Segments: the log is split into files named by their first LSN.
- Checkpoints: state is snapshotted with the LSN it reflects, written to a
  temp file, fsynced, renamed into place, and the directory fsynced. Segments
  wholly below the low-water mark are then deleted.
- Idempotent replay: recovery applies only records with LSN > checkpoint LSN.

Standard library only, Python 3.8+. Run `python3 reference_wal.py selftest`
for a crash simulation that cuts the log at every byte offset.
"""

import errno
import json
import os
import shutil
import struct
import sys
import tempfile
import zlib
from typing import Dict, Iterator, List, Optional, Tuple

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

HEADER = struct.Struct("<IQI")          # payload length, LSN, CRC32(length, LSN, payload)
SEGMENT_SUFFIX = ".log"
CHECKPOINT_MAGIC = b"CKPT1"


class CorruptLogError(Exception):
    """A record before the tail failed verification; the log cannot be trusted."""


class LogFailedError(Exception):
    """A previous fsync failed; the process must restart and recover."""


# ---------------------------------------------------------------- durability primitives

def sync_file(fd: int) -> None:
    """Flush a file's data to stable storage, as hard as the platform allows."""
    if fcntl is not None and hasattr(fcntl, "F_FULLFSYNC"):
        try:
            fcntl.fcntl(fd, fcntl.F_FULLFSYNC)     # macOS: plain fsync may stop at the drive cache
            return
        except OSError as e:
            # Fall back only when the filesystem does not support F_FULLFSYNC.
            # Any other error is a failed flush: falling back would retry it (rule 6).
            if e.errno not in (errno.ENOTSUP, errno.EINVAL, errno.ENOTTY):
                raise
    os.fsync(fd)


def sync_directory(path: str) -> None:
    """Make creates, renames and deletes inside `path` durable."""
    if os.name == "nt":                            # Windows cannot open directories for fsync
        return
    fd = os.open(path, os.O_RDONLY)
    try:
        sync_file(fd)
    finally:
        os.close(fd)


def frame(lsn: int, payload: bytes) -> bytes:
    crc = zlib.crc32(struct.pack("<IQ", len(payload), lsn) + payload)
    return HEADER.pack(len(payload), lsn, crc) + payload


def read_records(data: bytes, expected_lsn: int) -> Tuple[List[Tuple[int, bytes]], int]:
    """Return the valid records from the start of `data`, and the byte offset after the last one."""
    records, offset = [], 0
    while offset + HEADER.size <= len(data):
        length, lsn, crc = HEADER.unpack_from(data, offset)
        end = offset + HEADER.size + length
        if end > len(data) or lsn != expected_lsn:
            break
        payload = data[offset + HEADER.size:end]
        if zlib.crc32(struct.pack("<IQ", length, lsn) + payload) != crc:
            break
        records.append((lsn, payload))
        offset, expected_lsn = end, expected_lsn + 1
    return records, offset


# ---------------------------------------------------------------- the log

class WriteAheadLog:
    def __init__(self, directory: str, segment_bytes: int = 64 * 1024 * 1024) -> None:
        self.directory = directory
        self.segment_bytes = segment_bytes
        self._failed = False
        os.makedirs(directory, exist_ok=True)
        self._next_lsn = self._recover()
        self._active = open(self._segment_path(self._segments()[-1]), "ab")

    # -- recovery

    def _segments(self) -> List[int]:
        firsts = sorted(int(n[:-len(SEGMENT_SUFFIX)]) for n in os.listdir(self.directory)
                        if n.endswith(SEGMENT_SUFFIX) and n[:-len(SEGMENT_SUFFIX)].isdigit())
        return firsts

    def _segment_path(self, first_lsn: int) -> str:
        return os.path.join(self.directory, "%020d%s" % (first_lsn, SEGMENT_SUFFIX))

    def _create_segment(self, first_lsn: int) -> None:
        with open(self._segment_path(first_lsn), "ab") as handle:
            sync_file(handle.fileno())
        sync_directory(self.directory)            # otherwise the new file may vanish after a crash

    def _recover(self) -> int:
        segments = self._segments()
        if not segments:
            self._create_segment(1)
            return 1
        expected = segments[0]
        for index, first in enumerate(segments):
            if first != expected:
                raise CorruptLogError("segment %d starts at LSN %d, expected %d" % (index, first, expected))
            path = self._segment_path(first)
            with open(path, "rb") as handle:
                data = handle.read()
            records, valid_end = read_records(data, first)
            expected = first + len(records)
            if valid_end == len(data):
                continue
            if index != len(segments) - 1:
                raise CorruptLogError("invalid record in %s at byte %d (not the tail)" % (path, valid_end))
            # Torn tail in the newest segment: the write never completed, so it was never acknowledged.
            with open(path, "r+b") as handle:
                handle.truncate(valid_end)
                sync_file(handle.fileno())
        return expected

    # -- writing

    def _check(self) -> None:
        if self._failed:
            raise LogFailedError("an earlier fsync failed; restart the process and recover from the log")

    def _sync_active(self) -> None:
        try:
            self._active.flush()
            sync_file(self._active.fileno())
        except OSError:
            self._failed = True                    # never retry: the kernel may have discarded the data
            raise

    def append(self, payload: bytes, sync: bool = True) -> int:
        """Append one record. Returns its LSN. With sync=True it is durable when this returns."""
        return self.append_batch([payload], sync=sync)[0]

    def append_batch(self, payloads: List[bytes], sync: bool = True) -> List[int]:
        """Group commit: write several records, then one fsync for all of them."""
        self._check()
        lsns = []
        for payload in payloads:
            if self._active.tell() >= self.segment_bytes:
                self._sync_active()
                self._active.close()
                self._create_segment(self._next_lsn)
                self._active = open(self._segment_path(self._next_lsn), "ab")
            self._active.write(frame(self._next_lsn, payload))
            lsns.append(self._next_lsn)
            self._next_lsn += 1
        if sync:
            self._sync_active()
        return lsns

    def sync(self) -> None:
        self._check()
        self._sync_active()

    # -- reading and truncation

    @property
    def last_lsn(self) -> int:
        return self._next_lsn - 1

    def replay(self, after: int = 0) -> Iterator[Tuple[int, bytes]]:
        """Yield (lsn, payload) for every record with lsn > after, in order."""
        self._active.flush()
        segments = self._segments()
        for index, first in enumerate(segments):
            next_first = segments[index + 1] if index + 1 < len(segments) else None
            if next_first is not None and next_first <= after + 1:
                continue
            with open(self._segment_path(first), "rb") as handle:
                records, _ = read_records(handle.read(), first)
            for lsn, payload in records:
                if lsn > after:
                    yield lsn, payload

    def truncate_before(self, low_water_mark: int) -> int:
        """Delete whole segments whose records all have LSN < low_water_mark. Returns segments removed.

        The low-water mark is the smallest LSN anyone may still need: the latest checkpoint's
        LSN + 1, and no higher than what replicas, archivers or readers have consumed.
        """
        segments = self._segments()
        removed = 0
        for index, first in enumerate(segments[:-1]):          # never remove the active segment
            if segments[index + 1] <= low_water_mark:
                os.remove(self._segment_path(first))
                removed += 1
        if removed:
            sync_directory(self.directory)
        return removed

    def close(self) -> None:
        if not self._active.closed:
            if not self._failed:
                self._sync_active()
            self._active.close()


# ---------------------------------------------------------------- checkpoints

def write_checkpoint(path: str, lsn: int, state: bytes) -> None:
    """Atomically replace the checkpoint at `path` with (lsn, state)."""
    directory = os.path.dirname(os.path.abspath(path))
    body = struct.pack("<Q", lsn) + state
    data = CHECKPOINT_MAGIC + struct.pack("<I", zlib.crc32(body)) + body
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".checkpoint-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            sync_file(handle.fileno())             # 1. the new contents are on disk
        os.replace(tmp, path)                      # 2. swap it in
        sync_directory(directory)                  # 3. the swap itself is on disk
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def read_checkpoint(path: str) -> Tuple[int, bytes]:
    """Return (lsn, state), or (0, b"") when there is no checkpoint yet."""
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except FileNotFoundError:
        return 0, b""
    if not data.startswith(CHECKPOINT_MAGIC) or len(data) < len(CHECKPOINT_MAGIC) + 12:
        raise CorruptLogError("checkpoint %s is not a checkpoint file" % path)
    (crc,) = struct.unpack_from("<I", data, len(CHECKPOINT_MAGIC))
    body = data[len(CHECKPOINT_MAGIC) + 4:]
    if zlib.crc32(body) != crc:
        raise CorruptLogError("checkpoint %s failed its checksum" % path)
    (lsn,) = struct.unpack_from("<Q", body)
    return lsn, body[8:]


# ---------------------------------------------------------------- an example store

class KeyValueStore:
    """A durable dict: log every change first, apply it in memory, checkpoint now and then."""

    def __init__(self, directory: str, segment_bytes: int = 64 * 1024 * 1024) -> None:
        os.makedirs(directory, exist_ok=True)
        self._checkpoint_path = os.path.join(directory, "checkpoint")
        checkpoint_lsn, state = read_checkpoint(self._checkpoint_path)
        self.data: Dict[str, str] = json.loads(state) if state else {}
        self.wal = WriteAheadLog(os.path.join(directory, "wal"), segment_bytes)
        # The log must cover every LSN after the checkpoint, or acknowledged changes are missing.
        first_lsn = self.wal._segments()[0]
        if first_lsn > checkpoint_lsn + 1 or self.wal.last_lsn < checkpoint_lsn:
            raise CorruptLogError("log covers LSNs %d..%d but the checkpoint is at %d"
                                  % (first_lsn, self.wal.last_lsn, checkpoint_lsn))
        for _, payload in self.wal.replay(after=checkpoint_lsn):      # idempotent: only newer records
            self._apply(json.loads(payload))

    def _apply(self, op: dict) -> None:
        if op["op"] == "set":
            self.data[op["key"]] = op["value"]
        else:
            self.data.pop(op["key"], None)

    def set(self, key: str, value: str) -> None:
        op = {"op": "set", "key": key, "value": value}
        self.wal.append(json.dumps(op).encode())                       # 1. log, durably
        self._apply(op)                                                # 2. then apply

    def delete(self, key: str) -> None:
        op = {"op": "delete", "key": key}
        self.wal.append(json.dumps(op).encode())
        self._apply(op)

    def checkpoint(self, keep_from: Optional[int] = None) -> int:
        """Snapshot state, then drop log segments no longer needed. Returns the checkpoint LSN.

        `keep_from` lets other consumers (replicas, CDC readers) hold the low-water mark lower.
        """
        lsn = self.wal.last_lsn
        write_checkpoint(self._checkpoint_path, lsn, json.dumps(self.data, sort_keys=True).encode())
        low_water_mark = lsn + 1 if keep_from is None else min(lsn + 1, keep_from)
        self.wal.truncate_before(low_water_mark)
        return lsn

    def close(self) -> None:
        self.wal.close()


# ---------------------------------------------------------------- self test

def selftest() -> int:
    """Cut the newest segment at every byte offset and check recovery returns a committed prefix."""
    base = tempfile.mkdtemp(prefix="wal-selftest-")
    try:
        source = os.path.join(base, "source")
        store = KeyValueStore(source, segment_bytes=256)
        for i in range(12):
            store.set("k%d" % i, "v%d" % i)
        store.checkpoint()
        for i in range(12, 20):
            store.set("k%d" % i, "v%d" % i)
        store.close()

        wal_dir = os.path.join(source, "wal")
        newest = sorted(os.listdir(wal_dir))[-1]
        size = os.path.getsize(os.path.join(wal_dir, newest))
        for cut in range(size + 1):
            trial = os.path.join(base, "trial")
            shutil.rmtree(trial, ignore_errors=True)
            shutil.copytree(source, trial)
            with open(os.path.join(trial, "wal", newest), "r+b") as handle:
                handle.truncate(cut)
            recovered = KeyValueStore(trial, segment_bytes=256)
            n = len(recovered.data)
            expected = {"k%d" % i: "v%d" % i for i in range(n)}
            if recovered.data != expected or n < 12:
                print("FAIL at cut %d: recovered %r" % (cut, recovered.data))
                return 1
            recovered.close()
        print("OK: recovery returned a committed prefix at all %d cut points of %s" % (size + 1, newest))
        return 0
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["selftest"]:
        sys.exit(selftest())
    print(__doc__)
