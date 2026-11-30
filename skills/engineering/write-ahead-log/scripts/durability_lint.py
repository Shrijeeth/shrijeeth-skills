#!/usr/bin/env python3
"""Find code and configuration that risks losing or corrupting data on a crash.

Heuristic: it reads files, not the running system. Every finding is a
"violation" (very likely unsafe) or a "check" (confirm by reading the code).

Code rules: fsync errors ignored; atomic replace (rename) without fsync;
rename/create without fsyncing the parent directory; state files overwritten
in place. Languages: Python, Go, JavaScript/TypeScript, Rust, C/C++, Java/Kotlin.

Config rules: durability switched off or relaxed in PostgreSQL, SQLite, MySQL
(InnoDB/binlog) and Redis settings, whether in config files or in code.

Standard library only, Python 3.8+.
Exit codes: 0 by default; 1 with --fail-on when a finding at that level or
above remains; 2 on bad arguments.
"""

import argparse
import fnmatch
import hashlib
import json
import os
import re
import sys
from typing import Callable, Iterator, List, NamedTuple, Optional, Sequence

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", ".tox", "dist", "build", "target",
    "bin", "obj", "vendor", ".next", ".gradle", ".idea", ".vscode", "coverage", ".terraform",
    ".claude", ".agents", ".cursor", ".codex", ".gemini", ".windsurf",
}
CODE_EXT = {".py", ".go", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".rs", ".c", ".h", ".cc", ".cpp", ".hpp",
            ".java", ".kt", ".cs", ".rb", ".php"}
CONFIG_EXT = {".conf", ".cnf", ".ini", ".cfg", ".yml", ".yaml", ".toml", ".properties", ".sql", ".env", ".json"}
SEVERITY = {"check": 1, "violation": 2}
MAX_BYTES = 1_000_000
SELF = os.path.realpath(__file__)


class Finding(NamedTuple):
    rule: str
    severity: str
    file: str
    line: int
    message: str
    fix: str
    fingerprint: str


class Rule(NamedTuple):
    id: str
    severity: str
    message: str
    fix: str
    pattern: "re.Pattern"
    applies: Callable[[str], bool]


def ext(rel: str) -> str:
    return os.path.splitext(rel)[1].lower()


def is_code(rel: str) -> bool:
    return ext(rel) in CODE_EXT


def is_code_or_config(rel: str) -> bool:
    base = os.path.basename(rel).lower()
    return ext(rel) in CODE_EXT | CONFIG_EXT or base in ("postgresql.conf", "my.cnf", "redis.conf")


def is_test(rel: str) -> bool:
    parts = rel.lower().split("/")
    if any(p in ("test", "tests", "spec", "__tests__", "testdata", "fixtures") for p in parts[:-1]):
        return True
    return bool(re.match(r"(test_.*|.*_test\.\w+|.*\.(test|spec)\.\w+|conftest\.py)$", parts[-1]))


# ---------------------------------------------------------------- line rules

SETTING = r"""(?im)^(?!\s*[#;]|\s*--)[^\n]*?"""   # skip commented-out config lines

RULES = [
    Rule("fsync-error-ignored", "violation", "fsync failure is ignored",
         "Treat a failed fsync as fatal: stop writing, crash, and recover from the log. Retrying is unsafe "
         "because the kernel may already have dropped the data (PostgreSQL panics for this reason).",
         re.compile(
             r"""os\.fsync\([^\n]*\n\s*except[^\n]*:\s*\n\s*(?:pass|continue|\.\.\.)\b"""      # Python
             r"""|\b_\s*=\s*\w+(?:\.\w+)*\.Sync\(\)"""                                           # Go
             r"""|^\s*defer\s+\w+(?:\.\w+)*\.Sync\(\)"""                                          # Go, error lost
             r"""|^[ \t]*\w+(?:\.\w+)*\.Sync\(\)[ \t]*$"""                                        # Go, bare call
             r"""|\bfsync\(\s*[\w.]+\s*,\s*(?:\(\s*\)|function\s*\(\s*\))\s*(?:=>)?\s*\{\s*\}"""  # Node callback
             r"""|fsyncSync\([^)]*\)[^\n]*\n?\s*\}\s*catch\s*(?:\(\w*\))?\s*\{\s*\}"""            # Node try/catch
             r"""|\blet\s+_\s*=\s*[\w.]+\.sync_(?:all|data)\(\)|\.sync_(?:all|data)\(\)\.ok\(\)"""  # Rust
             r"""|^\s*(?:\(void\)\s*)?fsync\s*\([^;]*\)\s*;""",                                   # C, unchecked
             re.M),
         is_code),
    Rule("postgres-fsync-off", "violation", "PostgreSQL fsync is turned off",
         "Turn it back on. The PostgreSQL docs warn fsync=off can cause arbitrarily bad corruption after an OS "
         "or hardware crash. For speed, consider synchronous_commit=off, which risks loss, not corruption.",
         re.compile(SETTING + r"""\bfsync\s*[=:]\s*['"]?(?:off|false|0)\b"""), is_code_or_config),
    Rule("postgres-full-page-writes-off", "check", "PostgreSQL full_page_writes is turned off",
         "Safe only on storage that prevents torn pages (the docs cite ZFS); otherwise a crash mid-write can "
         "leave pages half written.",
         re.compile(SETTING + r"""\bfull_page_writes\s*[=:]\s*['"]?(?:off|false|0)\b"""), is_code_or_config),
    Rule("postgres-async-commit", "check", "PostgreSQL synchronous_commit is off",
         "Recent commits can be lost on a crash (the docs bound the window at three times wal_writer_delay). "
         "Acceptable only for data you can afford to lose; set it per transaction where possible.",
         re.compile(SETTING + r"""\bsynchronous_commit\s*[=:]\s*['"]?(?:off|false|0)\b"""), is_code_or_config),
    Rule("postgres-data-sync-retry-on", "check", "PostgreSQL data_sync_retry is on",
         "The docs say to enable it only after investigating how the OS treats buffered data after a "
         "write-back failure; otherwise a retry may report success after data was lost.",
         re.compile(SETTING + r"""\bdata_sync_retry\s*[=:]\s*['"]?(?:on|true|1)\b"""), is_code_or_config),
    Rule("sqlite-synchronous-off", "check", "SQLite synchronous is OFF",
         "SQLite stops syncing entirely. Use FULL for durable commits, or NORMAL in WAL mode if losing the "
         "latest commits on power loss is acceptable (they stay consistent).",
         re.compile(r"""(?i)\bPRAGMA\s+(?:\w+\.)?synchronous\s*=\s*['"]?(?:OFF|0)\b"""), is_code_or_config),
    Rule("sqlite-journal-off", "check", "SQLite journal_mode is OFF or MEMORY",
         "No on-disk journal means a crash during a transaction cannot be rolled back. Use WAL or DELETE.",
         re.compile(r"""(?i)\bPRAGMA\s+(?:\w+\.)?journal_mode\s*=\s*['"]?(?:OFF|MEMORY)\b"""), is_code_or_config),
    Rule("mysql-flush-relaxed", "check", "MySQL/InnoDB does not flush the log on every commit",
         "With innodb_flush_log_at_trx_commit 0 or 2, or sync_binlog 0, recent commits can be lost on a crash. "
         "Use 1 where every commit must survive.",
         re.compile(SETTING + r"""\b(?:innodb_flush_log_at_trx_commit\s*[=:]\s*['"]?[02]\b|sync_binlog\s*[=:]\s*['"]?0\b)"""),
         is_code_or_config),
    Rule("redis-aof-relaxed", "check", "Redis append-only file is off or never fsynced by Redis",
         "appendonly no or appendfsync no leaves durability to snapshots or the OS. Use appendfsync always or "
         "everysec, depending on how much loss is acceptable.",
         re.compile(SETTING + r"""\b(?:appendonly\s+no|appendfsync\s+no)\b"""), is_code_or_config),
]


# ---------------------------------------------------------------- file-level rules

RENAME = re.compile(r"""\bos\.(?:replace|rename)\(|\brenameSync\(|\bfs\.rename\(|\bos\.Rename\(|\bstd::fs::rename\(|"""
                    r"""\bfs::rename\(|\brename\s*\(|ATOMIC_MOVE|\bFile\.Move\(|\bFile\.Replace\(""")
SYNC = re.compile(r"""\bfsync\b|\bfdatasync\b|\.Sync\(\)|\bsync_all\(|\bsync_data\(|\.force\(\s*(?:true|false)\s*\)|"""
                  r"""F_FULLFSYNC|\bFlush\(\s*true\s*\)|\bfsyncSync\(|getFD\(\)\.sync\(\)""")
DIR_SYNC = re.compile(r"""O_DIRECTORY|sync_?dir|fsync_?dir|dir_?sync|syncDir|SyncDir|os\.open\([^)]*(?:dirname|parent|dir)"""
                      r"""|os\.Open\([^)]*(?:Dir|dir)\b[^)]*\)[\s\S]{0,200}\.Sync\(\)|File::open\([^)]*parent""", re.I)
WRITE_CALL = re.compile(
    r"""open\([^)\n]*['"]w[b+]?['"]|\.write_(?:text|bytes)\(|writeFileSync\(|fs\.writeFile\(|os\.WriteFile\(|"""
    r"""ioutil\.WriteFile\(|Files\.write(?:String)?\(|File\.WriteAll(?:Text|Bytes)\(|std::fs::write\(|fs::write\(""")
STATE_WORD = re.compile(r"""\b(?:state|checkpoint|snapshot|offset|cursor|progress|manifest|journal|wal|ledger|queue|"""
                        r"""index|db|database|store)\b|\b(?:data|config|settings)\.json\b""", re.I)


def fingerprint(rule: str, rel: str, text: str) -> str:
    return hashlib.sha256(("%s|%s|%s" % (rule, rel, text.strip())).encode()).hexdigest()[:16]


def file_findings(rel: str, text: str) -> List[Finding]:
    found = []
    if not is_code(rel):
        return found

    def line_of(match: "re.Match") -> int:
        return text.count("\n", 0, match.start()) + 1

    rename = RENAME.search(text)
    if rename and not SYNC.search(text):
        found.append(Finding(
            "rename-without-fsync", "violation", rel, line_of(rename), "Atomic replace without fsync",
            "Write the temp file, fsync it, rename it over the target, then fsync the directory. Without the "
            "first fsync, a crash can leave the renamed file empty or partial.",
            fingerprint("rename-without-fsync", rel, rename.group(0))))
    elif rename and not DIR_SYNC.search(text):
        found.append(Finding(
            "no-directory-fsync", "check", rel, line_of(rename), "Rename without fsyncing the parent directory",
            "After create, rename or delete, fsync the parent directory, or the change itself may not survive a "
            "crash (POSIX rename is atomic in normal operation, not across crashes).",
            fingerprint("no-directory-fsync", rel, rename.group(0))))
    if not rename:
        for match in WRITE_CALL.finditer(text):
            start = text.rfind("\n", 0, match.start()) + 1
            end = text.find("\n", match.end())
            if not STATE_WORD.search(text[start:end if end != -1 else len(text)]):
                continue
            found.append(Finding(
                "state-file-overwritten-in-place", "check", rel, line_of(match), "State file overwritten in place",
                "A crash mid-write leaves it truncated or mixed. Write a temp file, fsync, rename, fsync the "
                "directory; or append to a log; or keep the state in an embedded database.",
                fingerprint("state-in-place", rel, match.group(0))))
    return found


# ---------------------------------------------------------------- scanning and reporting

def walk(root: str, excludes: Sequence[str], default_skip: bool) -> Iterator[str]:
    for here, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != ".git" and (not default_skip or d not in SKIP_DIRS))
        for name in sorted(files):
            path = os.path.join(here, name)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if os.path.realpath(path) == SELF or any(fnmatch.fnmatch(rel, p) for p in excludes):
                continue
            yield rel


def read_text(path: str) -> Optional[str]:
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        return None
    return None if b"\0" in data[:8192] else data.decode("utf-8", errors="replace")


def scan(root: str, excludes: Sequence[str], default_skip: bool, include_tests: bool = False) -> List[Finding]:
    findings = []
    for rel in walk(root, excludes, default_skip):
        if not is_code_or_config(rel) or (is_test(rel) and not include_tests):
            continue
        text = read_text(os.path.join(root, rel))
        if text is None:
            continue
        for rule in RULES:
            if rule.applies(rel):
                for m in rule.pattern.finditer(text):
                    findings.append(Finding(rule.id, rule.severity, rel, text.count("\n", 0, m.start()) + 1,
                                            rule.message, rule.fix, fingerprint(rule.id, rel, m.group(0))))
        findings.extend(file_findings(rel, text))
    return findings


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Find code and config that risks data loss on a crash.")
    parser.add_argument("--root", default=".", help="directory to scan (default: .)")
    parser.add_argument("--exclude", action="append", default=[], metavar="GLOB", help="glob to skip; repeatable")
    parser.add_argument("--no-default-skip", action="store_true",
                        help="also scan directories skipped by default (build, bin, vendor, dist, target, ...)")
    parser.add_argument("--include-tests", action="store_true",
                        help="also scan test files (skipped by default: they often hold unsafe examples on purpose)")
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    parser.add_argument("--fail-on", choices=("violation", "check"),
                        help="exit 1 if a finding at this severity or above remains")
    baseline = parser.add_mutually_exclusive_group()
    baseline.add_argument("--write-baseline", metavar="FILE", help="record today's findings in FILE and exit 0")
    baseline.add_argument("--baseline", metavar="FILE", help="ignore findings recorded in FILE")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        parser.error("--root %s is not a directory" % args.root)
    findings = scan(root, args.exclude, not args.no_default_skip, args.include_tests)

    if args.write_baseline:
        keys = sorted({f.fingerprint for f in findings})
        with open(args.write_baseline, "w", encoding="utf-8") as handle:
            json.dump({"version": 1, "fingerprints": keys}, handle, indent=2)
            handle.write("\n")
        print("Wrote %d known finding(s) to %s." % (len(keys), args.write_baseline))
        return 0

    fixed = 0
    if args.baseline:
        try:
            with open(args.baseline, encoding="utf-8") as handle:
                known = set(json.load(handle)["fingerprints"])
        except (OSError, ValueError, KeyError, TypeError) as err:
            parser.error("--baseline %s is not a file written by --write-baseline (%s)" % (args.baseline, err))
        fixed = len(known - {f.fingerprint for f in findings})
        findings = [f for f in findings if f.fingerprint not in known]

    findings.sort(key=lambda f: (-SEVERITY[f.severity], f.file, f.line))
    if args.json:
        print(json.dumps({"findings": [f._asdict() for f in findings], "fixed_since_baseline": fixed}, indent=2))
    else:
        for f in findings:
            print("%s %s:%d [%s] %s. Fix: %s" % (f.severity.upper(), f.file, f.line, f.rule, f.message, f.fix))
        v = sum(1 for f in findings if f.severity == "violation")
        print("\n%d violation(s), %d check(s)." % (v, len(findings) - v))
        if fixed:
            print("%d baseline finding(s) are fixed. Re-run with --write-baseline to lock in the progress." % fixed)

    if args.fail_on and any(SEVERITY[f.severity] >= SEVERITY[args.fail_on] for f in findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
