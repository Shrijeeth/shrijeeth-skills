"""Tests for skills/engineering/write-ahead-log/scripts (reference_wal.py, durability_lint.py).

Run: python3 -m unittest discover -s tests
"""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import tempfile
import textwrap
import unittest
from unittest import mock

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "skills", "engineering", "write-ahead-log", "scripts")


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(SCRIPTS, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


wal = load("reference_wal")
lint = load("durability_lint")


class ReferenceWalTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def path(self, *parts):
        return os.path.join(self.dir, *parts)

    def test_records_survive_reopen_and_segments_roll(self):
        log = wal.WriteAheadLog(self.path("wal"), segment_bytes=100)
        lsns = [log.append(("record-%d" % i).encode()) for i in range(20)]
        log.append_batch([b"a", b"b", b"c"])
        log.close()
        self.assertEqual(lsns, list(range(1, 21)))
        self.assertGreater(len(os.listdir(self.path("wal"))), 1)
        reopened = wal.WriteAheadLog(self.path("wal"), segment_bytes=100)
        replayed = list(reopened.replay())
        self.assertEqual([l for l, _ in replayed], list(range(1, 24)))
        self.assertEqual(replayed[-1], (23, b"c"))
        self.assertEqual(reopened.append(b"next"), 24)

    def test_torn_tail_is_truncated_at_every_offset(self):
        log = wal.WriteAheadLog(self.path("src"))
        for i in range(5):
            log.append(("value-%d" % i).encode())
        log.close()
        segment = os.listdir(self.path("src"))[0]
        size = os.path.getsize(self.path("src", segment))
        for cut in range(size + 1):
            trial = self.path("trial-%d" % cut)
            shutil.copytree(self.path("src"), trial)
            with open(os.path.join(trial, segment), "r+b") as handle:
                handle.truncate(cut)
            recovered = list(wal.WriteAheadLog(trial).replay())
            self.assertEqual(recovered, [(i + 1, ("value-%d" % i).encode()) for i in range(len(recovered))])
            self.assertEqual(os.path.getsize(os.path.join(trial, segment)) <= cut, True)

    def test_flipped_byte_in_tail_drops_only_the_tail(self):
        log = wal.WriteAheadLog(self.path("wal"))
        for i in range(3):
            log.append(b"x" * 10)
        log.close()
        segment = self.path("wal", os.listdir(self.path("wal"))[0])
        with open(segment, "r+b") as handle:
            handle.seek(-1, os.SEEK_END)
            handle.write(b"Y")
        self.assertEqual([l for l, _ in wal.WriteAheadLog(self.path("wal")).replay()], [1, 2])

    def test_corruption_before_the_tail_is_fatal(self):
        log = wal.WriteAheadLog(self.path("wal"), segment_bytes=60)
        for i in range(10):
            log.append(b"payload-%d" % i)
        log.close()
        first = self.path("wal", sorted(os.listdir(self.path("wal")))[0])
        with open(first, "r+b") as handle:
            handle.seek(wal.HEADER.size + 2)
            handle.write(b"!")
        with self.assertRaises(wal.CorruptLogError):
            wal.WriteAheadLog(self.path("wal"), segment_bytes=60)

    def test_failed_fsync_poisons_the_log(self):
        log = wal.WriteAheadLog(self.path("wal"))
        with mock.patch.object(wal, "sync_file", side_effect=OSError("EIO")):
            with self.assertRaises(OSError):
                log.append(b"lost?")
        with self.assertRaises(wal.LogFailedError):
            log.append(b"after failure")

    def test_store_checkpoint_truncates_and_recovers(self):
        store = wal.KeyValueStore(self.path("kv"), segment_bytes=120)
        for i in range(30):
            store.set("k%d" % i, str(i))
        store.delete("k0")
        segments_before = len(os.listdir(self.path("kv", "wal")))
        checkpoint_lsn = store.checkpoint()
        self.assertLess(len(os.listdir(self.path("kv", "wal"))), segments_before)
        store.set("after", "checkpoint")
        store.close()
        recovered = wal.KeyValueStore(self.path("kv"), segment_bytes=120)
        expected = {"k%d" % i: str(i) for i in range(1, 30)}
        expected["after"] = "checkpoint"
        self.assertEqual(recovered.data, expected)
        self.assertEqual(wal.read_checkpoint(self.path("kv", "checkpoint"))[0], checkpoint_lsn)

    def test_missing_log_after_checkpoint_is_detected(self):
        store = wal.KeyValueStore(self.path("kv"))
        store.set("a", "1")
        store.checkpoint()
        store.close()
        shutil.rmtree(self.path("kv", "wal"))
        with self.assertRaises(wal.CorruptLogError):
            wal.KeyValueStore(self.path("kv"))

    def test_corrupt_checkpoint_is_detected(self):
        wal.write_checkpoint(self.path("ckpt"), 7, b"state")
        self.assertEqual(wal.read_checkpoint(self.path("ckpt")), (7, b"state"))
        with open(self.path("ckpt"), "r+b") as handle:
            handle.seek(-1, os.SEEK_END)
            handle.write(b"!")
        with self.assertRaises(wal.CorruptLogError):
            wal.read_checkpoint(self.path("ckpt"))

    def test_selftest(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(wal.selftest(), 0)


class DurabilityLintTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)

    def write(self, rel, body):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(textwrap.dedent(body))

    def run_lint(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = lint.main(["--root", self.root, "--json", *args])
        return code, json.loads(out.getvalue())

    def rules(self, result):
        return sorted({(f["rule"], f["file"]) for f in result["findings"]})

    def test_flags_unsafe_code_and_config(self):
        self.write("save.py", """\
            import json, os
            def save(state):
                with open("state.json.tmp", "w") as f:
                    json.dump(state, f)
                os.replace("state.json.tmp", "state.json")
            """)
        self.write("legacy.py", """\
            import json
            def save(state):
                with open("progress.json", "w") as f:
                    json.dump(state, f)
            """)
        self.write("swallow.py", """\
            import os
            def flush(fd):
                try:
                    os.fsync(fd)
                except OSError:
                    pass
            """)
        self.write("log.go", """\
            package log
            func write(f *os.File, b []byte) {
                f.Write(b)
                f.Sync()
                _ = f.Sync()
            }
            """)
        self.write("half.go", """\
            package log
            func swap(tmp, dst string, f *os.File) error {
                if err := f.Sync(); err != nil { return err }
                return os.Rename(tmp, dst)
            }
            """)
        self.write("db/postgresql.conf", "fsync = off\n#full_page_writes = off\nsynchronous_commit = off\n")
        self.write("db/my.cnf", "[mysqld]\ninnodb_flush_log_at_trx_commit = 2\n")
        self.write("cache/redis.conf", "appendonly no\n")
        self.write("app/db.ts", 'db.exec("PRAGMA synchronous = OFF; PRAGMA journal_mode = MEMORY");\n')
        code, result = self.run_lint("--fail-on", "violation")
        self.assertEqual(code, 1)
        self.assertEqual(self.rules(result), [
            ("fsync-error-ignored", "log.go"),
            ("fsync-error-ignored", "swallow.py"),
            ("mysql-flush-relaxed", "db/my.cnf"),
            ("no-directory-fsync", "half.go"),
            ("postgres-async-commit", "db/postgresql.conf"),
            ("postgres-fsync-off", "db/postgresql.conf"),
            ("redis-aof-relaxed", "cache/redis.conf"),
            ("rename-without-fsync", "save.py"),
            ("sqlite-journal-off", "app/db.ts"),
            ("sqlite-synchronous-off", "app/db.ts"),
            ("state-file-overwritten-in-place", "legacy.py"),
        ])
        self.assertEqual(sum(1 for f in result["findings"] if f["file"] == "log.go"), 2)

    def test_safe_atomic_write_is_clean(self):
        self.write("safe.py", """\
            import os
            def save(path, data):
                tmp = path + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, path)
                fd = os.open(os.path.dirname(path) or ".", os.O_RDONLY)
                try:
                    os.fsync(fd)
                finally:
                    os.close(fd)
            """)
        self.write("db/postgresql.conf", "fsync = on\nsynchronous_commit = on\n")
        code, result = self.run_lint("--fail-on", "check")
        self.assertEqual((code, result["findings"]), (0, []))

    def test_reference_implementation_is_clean(self):
        shutil.copy(os.path.join(SCRIPTS, "reference_wal.py"), os.path.join(self.root, "reference_wal.py"))
        self.assertEqual(self.run_lint()[1]["findings"], [])

    def test_test_files_skipped_unless_asked(self):
        self.write("tests/test_db.py", 'conn.execute("PRAGMA synchronous = OFF")\n')
        self.assertEqual(self.run_lint()[1]["findings"], [])
        self.assertEqual(self.rules(self.run_lint("--include-tests")[1]),
                         [("sqlite-synchronous-off", "tests/test_db.py")])

    def test_baseline(self):
        self.write("legacy.py", 'open("checkpoint.dat", "wb").write(b"x")\n')
        baseline = os.path.join(self.root, "..", os.path.basename(self.root) + "-baseline.json")
        self.addCleanup(lambda: os.path.exists(baseline) and os.remove(baseline))
        with contextlib.redirect_stdout(io.StringIO()):
            lint.main(["--root", self.root, "--write-baseline", baseline])
        code, result = self.run_lint("--baseline", baseline, "--fail-on", "check")
        self.assertEqual((code, result["findings"]), (0, []))


if __name__ == "__main__":
    unittest.main()
