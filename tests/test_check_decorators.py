"""Tests for skills/engineering/decorator-pattern/scripts/check_decorators.py.

Run: python3 -m unittest discover -s tests
"""

import contextlib
import importlib.util
import io
import json
import os
import tempfile
import textwrap
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "skills", "engineering",
                      "decorator-pattern", "scripts", "check_decorators.py")
spec = importlib.util.spec_from_file_location("check_decorators", SCRIPT)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class CheckDecoratorsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, rel, body):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(textwrap.dedent(body))

    def run_check(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check.main(["--root", self.root, "--json", *args])
        return code, json.loads(out.getvalue())

    def summary(self, result):
        return sorted((f["level"], f["decorator"], f["component"]) for f in result["findings"])

    def gaps_message(self, result, decorator):
        return next(f["message"] for f in result["findings"] if f["decorator"] == decorator)

    def test_java_default_method_gap_and_concrete_extension(self):
        self.write("src/Repo.java", """\
            public interface Repo {
                String find(String id);
                // A default method: decorators must forward it explicitly.
                default String describe() { return "repo"; }
            }
            """)
        self.write("src/JdbcRepo.java", """\
            public class JdbcRepo implements Repo {
                public String find(String id) { return "row"; }
                public void close() {}
            }
            """)
        self.write("src/LoggingRepo.java", """\
            public class LoggingRepo implements Repo {
                private final Repo inner;
                private final Logger log = Logger.getLogger("x");
                public LoggingRepo(final Repo inner) { this.inner = inner; }
                @Override public String find(String id) { log.info(id); return inner.find(id); }
            }
            """)
        self.write("src/CachingRepo.java", """\
            public class CachingRepo implements Repo {
                private final Repo inner;
                public CachingRepo(Repo inner) { this.inner = inner; }
                public String find(String id) { return inner.find(id); }
                public String describe() { return inner.describe(); }
            }
            """)
        self.write("src/TimedRepo.java", """\
            public class TimedRepo extends JdbcRepo {
                private final JdbcRepo inner;
                public TimedRepo(JdbcRepo inner) { this.inner = inner; }
                @Override public String find(String id) { return inner.find(id); }
            }
            """)
        code, result = self.run_check("--fail")
        self.assertEqual(code, 1)
        self.assertEqual(self.summary(result), [
            ("info", "CachingRepo", "Repo"),
            ("warning", "LoggingRepo", "Repo"),
            ("warning", "TimedRepo", "JdbcRepo"),
        ])
        self.assertIn("does not forward describe", self.gaps_message(result, "LoggingRepo"))
        self.assertIn("extends the concrete class JdbcRepo", self.gaps_message(result, "TimedRepo"))
        self.assertIn("close", self.gaps_message(result, "TimedRepo"))

    def test_python_abc_protocol_and_getattr(self):
        self.write("app/notifier.py", """\
            from abc import ABC, abstractmethod
            from typing import Protocol

            class Notifier(ABC):
                @abstractmethod
                def send(self, msg: str) -> None: ...

                def send_many(self, msgs):
                    for m in msgs:
                        self.send(m)

            class SmsNotifier(Notifier):
                def __init__(self, inner: "Notifier") -> None:
                    self.inner = inner
                def send(self, msg):
                    self.inner.send(msg)

            class Clock(Protocol):
                def now(self) -> float: ...

            class FrozenClock:
                def __init__(self, inner: Clock) -> None:
                    self.inner = inner

            class Traced(Notifier):
                def __init__(self, inner: Notifier) -> None:
                    self.inner = inner
                def send(self, msg):
                    self.inner.send(msg)
                def __getattr__(self, name):
                    return getattr(self.inner, name)
            """)
        _, result = self.run_check()
        self.assertEqual(self.summary(result), [("info", "Traced", "Notifier"), ("warning", "SmsNotifier", "Notifier")])
        self.assertIn("send_many", self.gaps_message(result, "SmsNotifier"))
        self.assertIn("delegation", self.gaps_message(result, "Traced"))

    def test_typescript_kotlin_csharp(self):
        self.write("web/store.ts", """\
            export interface Store { get(key: string): Promise<string>; }
            export abstract class BaseStore implements Store {
              abstract get(key: string): Promise<string>;
              keys(): string[] { return []; }
            }
            export class CachedStore extends BaseStore {
              constructor(private readonly inner: BaseStore) { super(); }
              async get(key: string): Promise<string> { return this.inner.get(key); }
            }
            export class LoggedStore implements Store {
              constructor(private readonly inner: Store) {}
              get(key: string): Promise<string> { return this.inner.get(key); }
            }
            """)
        self.write("android/Repo.kt", """\
            interface Repo {
                fun find(id: String): String
                fun describe(): String { return "repo" }
            }
            class LoggingRepo(private val inner: Repo) : Repo by inner {
                override fun find(id: String): String = inner.find(id)
            }
            class MeteredRepo(private val inner: Repo) : Repo {
                override fun find(id: String): String = inner.find(id)
            }
            """)
        self.write("svc/Repo.cs", """\
            public interface IRepo {
                string Find(string id);
                string Describe() => "repo";
            }
            public sealed class RetryingRepo : IRepo {
                private readonly IRepo _inner;
                public RetryingRepo(IRepo inner) { _inner = inner; }
                public string Find(string id) => _inner.Find(id);
                public string Describe() => _inner.Describe();
            }
            """)
        _, result = self.run_check()
        self.assertEqual(self.summary(result), [
            ("info", "LoggedStore", "Store"),
            ("info", "LoggingRepo", "Repo"),
            ("info", "RetryingRepo", "IRepo"),
            ("warning", "CachedStore", "BaseStore"),
            ("warning", "MeteredRepo", "Repo"),
        ])
        self.assertIn("keys", self.gaps_message(result, "CachedStore"))
        self.assertIn("describe", self.gaps_message(result, "MeteredRepo"))

    def test_typescript_inherited_no_op_base_and_get_method(self):
        self.write("src/store.ts", """\
            export interface BlobStore {
              get(key: string): Promise<string>;
              list(prefix: string): Promise<string[]>;
              close(): Promise<void>;
            }
            export abstract class BaseStore implements BlobStore {
              abstract get(key: string): Promise<string>;
              async list(_p: string): Promise<string[]> { return []; }
              async close(): Promise<void> {}
            }
            export class EncryptingStore extends BaseStore {
              constructor(private readonly inner: BlobStore) { super(); }
              async get(k: string) { return this.inner.get(k); }
            }
            export abstract class ForwardingStore implements BlobStore {
              constructor(protected readonly inner: BlobStore) {}
              get(k: string) { return this.inner.get(k); }
              list(p: string) { return this.inner.list(p); }
              close() { return this.inner.close(); }
            }
            export class TracingStore extends ForwardingStore {
              get(k: string) { return this.inner.get(k); }
            }
            export class LoggingStore implements BlobStore {
              constructor(private readonly inner: BlobStore) {}
              list(p: string) { return this.inner.list(p); }
              close() { return this.inner.close(); }
            }
            """)
        _, result = self.run_check()
        summary = self.summary(result)
        self.assertIn(("warning", "EncryptingStore", "BlobStore"), summary)
        message = self.gaps_message(result, "EncryptingStore")
        self.assertIn("close (inherited from BaseStore)", message)
        self.assertIn("list (inherited from BaseStore)", message)
        self.assertIn(("info", "ForwardingStore", "BlobStore"), summary)   # a forwarding base decorator
        # `get` is a TypeScript method; an interface method with no body is a compile error, not a gap.
        self.assertIn(("info", "LoggingStore", "BlobStore"), summary)
        store = next(d for d in check.parse_braces("s.ts", "interface S { get(k: string): string; }", "ts"))
        self.assertIn("get", store.methods)

    def test_no_default_skip(self):
        self.write("build/legacy.py", """\
            class Base:
                def run(self): return 1
            class Wrapper(Base):
                def __init__(self, inner: Base): self.inner = inner
            """)
        self.assertEqual(self.run_check()[1]["findings"], [])
        self.assertEqual(self.summary(self.run_check("--no-default-skip")[1]), [("warning", "Wrapper", "Base")])

    def test_baseline(self):
        self.write("a.py", """\
            class Base:
                def run(self): return 1
                def stop(self): return 2
            class Wrapper(Base):
                def __init__(self, inner: Base): self.inner = inner
                def run(self): return self.inner.run()
            """)
        baseline = os.path.join(self.root, "baseline.json")
        with contextlib.redirect_stdout(io.StringIO()):
            check.main(["--root", self.root, "--write-baseline", baseline])
        code, result = self.run_check("--baseline", baseline, "--fail", "--warnings-only")
        self.assertEqual((code, result["findings"]), (0, []))


if __name__ == "__main__":
    unittest.main()
