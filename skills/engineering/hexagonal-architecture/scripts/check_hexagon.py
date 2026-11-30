#!/usr/bin/env python3
"""Check that the hexagon (the app) does not depend on its adapters.

Reports every import inside an --app directory that reaches into an
--adapters path or a --forbid package. Understands Python, JavaScript and
TypeScript, Go, Java, Kotlin, Scala and C#. Standard library only.

Exit codes: 0 clean, 1 violations found, 2 bad arguments.
"""

import argparse
import ast
import fnmatch
import json
import os
import re
import sys
from typing import Iterator, List, NamedTuple, Optional, Sequence, Tuple

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv",
    "dist", "build", "target", "bin", "obj", "vendor", ".next", ".turbo",
}

LANGUAGES = {
    ".py": "python",
    ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js",
    ".ts": "js", ".tsx": "js", ".mts": "js", ".cts": "js",
    ".go": "go",
    ".java": "jvm", ".kt": "jvm", ".kts": "jvm", ".scala": "jvm",
    ".cs": "csharp",
}

JS_RESOLVE_SUFFIXES = ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts",
                       "/index.ts", "/index.tsx", "/index.js", "/index.jsx")


class Import(NamedTuple):
    line: int
    spec: str      # the import as written
    relative: bool  # resolved against the importing file, not the project


class Violation(NamedTuple):
    file: str
    line: int
    spec: str
    reason: str


# ---------------------------------------------------------------- parsing

def strip_c_comments(text: str) -> str:
    """Blank out // and /* */ comments, keeping line numbers and strings intact."""
    out = []
    i, n = 0, len(text)
    quote = None
    while i < n:
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == quote or (c == "\n" and quote != "`"):
                quote = None
            i += 1
        elif c in "\"'`":
            quote = c
            out.append(c)
            i += 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j == -1 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j == -1 else j + 2
            out.append("\n" * text.count("\n", i, j))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def python_imports(text: str) -> List[Import]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        found = []
        for no, line in enumerate(text.splitlines(), 1):
            m = re.match(r"\s*(?:from\s+(\.*[\w.]*)\s+import|import\s+([\w.]+))", line)
            if m:
                spec = m.group(1) or m.group(2)
                found.append(Import(no, spec, spec.startswith(".")))
        return found
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append(Import(node.lineno, alias.name, False))
        elif isinstance(node, ast.ImportFrom):
            spec = "." * node.level + (node.module or "")
            if node.level and not node.module:
                # `from . import x` imports sibling modules: report each one.
                for alias in node.names:
                    found.append(Import(node.lineno, spec + alias.name, True))
            else:
                found.append(Import(node.lineno, spec, node.level > 0))
    return found


JS_PATTERNS = [
    re.compile(r"""\bfrom\s*(['"])([^'"\n]+)\1"""),
    re.compile(r"""\bimport\s*(['"])([^'"\n]+)\1"""),
    re.compile(r"""\bimport\s*\(\s*(['"])([^'"\n]+)\1\s*\)"""),
    re.compile(r"""\brequire\s*\(\s*(['"])([^'"\n]+)\1\s*\)"""),
]


def js_imports(text: str) -> List[Import]:
    code = strip_c_comments(text)
    found = {}
    for pattern in JS_PATTERNS:
        for m in pattern.finditer(code):
            spec = m.group(2)
            found[(m.start(2), spec)] = Import(line_of(code, m.start(2)), spec, spec.startswith("."))
    return [found[k] for k in sorted(found)]


def go_imports(text: str) -> List[Import]:
    code = strip_c_comments(text)
    found = []
    for m in re.finditer(r"\bimport\s*\(([^)]*)\)", code):
        for s in re.finditer(r'"([^"\n]+)"', m.group(1)):
            found.append(Import(line_of(code, m.start(1) + s.start(1)), s.group(1), False))
    for m in re.finditer(r'\bimport\s+(?:[\w.]+\s+)?"([^"\n]+)"', code):
        found.append(Import(line_of(code, m.start(1)), m.group(1), False))
    return sorted(found)


def jvm_imports(text: str) -> List[Import]:
    code = strip_c_comments(text)
    return [Import(line_of(code, m.start(1)), m.group(1), False)
            for m in re.finditer(r"^\s*import\s+(?:static\s+)?([\w.]+)", code, re.M)]


def csharp_imports(text: str) -> List[Import]:
    code = strip_c_comments(text)
    return [Import(line_of(code, m.start(1)), m.group(1), False)
            for m in re.finditer(r"^\s*(?:global\s+)?using\s+(?:static\s+)?(?:\w+\s*=\s*)?([\w.]+)\s*;", code, re.M)]


PARSERS = {
    "python": python_imports,
    "js": js_imports,
    "go": go_imports,
    "jvm": jvm_imports,
    "csharp": csharp_imports,
}


# ---------------------------------------------------------------- matching

def norm(path: str) -> str:
    return os.path.normpath(path).replace(os.sep, "/")


def inside(path: str, directory: str) -> bool:
    return path == directory or path.startswith(directory.rstrip("/") + "/")


def module_forms(rel_path: str) -> List[Tuple[str, ...]]:
    """Ways an absolute import may name a project path: its trailing segments.

    `src/shop/adapters` may be imported as `src.shop.adapters` or `shop.adapters`.
    Single trailing segments are not used (too likely to be a third-party name)
    unless the path has only one segment.
    """
    parts = tuple(p for p in re.sub(r"\.(py|ts|tsx|js|jsx|go|java|kt|cs)$", "", rel_path).split("/") if p)
    shortest = 1 if len(parts) == 1 else 2
    return [parts[i:] for i in range(0, len(parts) - shortest + 1)]


def split_spec(spec: str, lang: str) -> Tuple[str, ...]:
    if lang in ("python", "jvm", "csharp"):
        return tuple(p for p in spec.split(".") if p)
    parts = [p for p in spec.split("/") if p]
    return tuple(parts)


def starts_with(parts: Tuple[str, ...], prefix: Tuple[str, ...]) -> bool:
    return len(parts) >= len(prefix) and parts[:len(prefix)] == prefix


def resolve_relative(file_rel: str, imp: Import, lang: str) -> str:
    base = os.path.dirname(file_rel)
    if lang == "python":
        dots = len(imp.spec) - len(imp.spec.lstrip("."))
        for _ in range(dots - 1):
            base = os.path.dirname(base)
        rest = imp.spec[dots:].replace(".", "/")
        return norm(os.path.join(base, rest)) if rest else norm(base)
    return norm(os.path.join(base, imp.spec))


def go_module_path(root: str) -> Optional[str]:
    try:
        with open(os.path.join(root, "go.mod"), encoding="utf-8") as handle:
            m = re.search(r"^module\s+(\S+)", handle.read(), re.M)
    except OSError:
        return None
    return m.group(1) if m else None


def check_import(file_rel: str, imp: Import, lang: str, adapters: Sequence[str],
                 forbid: Sequence[str], go_module: Optional[str] = None) -> Optional[str]:
    if imp.relative:
        target = resolve_relative(file_rel, imp, lang)
        candidates = [target] + [target + s for s in JS_RESOLVE_SUFFIXES if lang == "js" and s]
        for adapter in adapters:
            if any(inside(c, adapter) for c in candidates) or (lang == "python" and inside(target + ".py", adapter)):
                return "reaches into adapter path '%s'" % adapter
        return None

    spec = imp.spec[len("node:"):] if lang == "js" and imp.spec.startswith("node:") else imp.spec
    parts = split_spec(spec, lang)
    local = parts
    if lang == "go" and go_module and (spec == go_module or spec.startswith(go_module + "/")):
        local = split_spec(spec[len(go_module):], lang)
    # Path aliases such as `@/adapters/x`, `~/adapters/x` or `@app/adapters/x` point
    # into the project, so any trailing segments of an adapter path may follow them.
    aliased = lang == "js" and bool(parts) and parts[0][0] in "@~#$"
    for adapter in adapters:
        for form in module_forms(adapter):
            if starts_with(local, form):
                return "reaches into adapter path '%s'" % adapter
        if aliased:
            segments = module_forms(adapter)[0]
            if any(starts_with(parts[1:], segments[i:]) for i in range(len(segments))):
                return "reaches into adapter path '%s'" % adapter

    sep = "/" if lang in ("js", "go") else "."
    for package in forbid:
        prefix = tuple(p for p in package.split(sep) if p)
        if prefix and starts_with(parts, prefix):
            return "uses forbidden package '%s'" % package
    return None


# ---------------------------------------------------------------- walking

def source_files(directory: str, root: str, excludes: Sequence[str],
                 default_skip: bool = True) -> Iterator[Tuple[str, str]]:
    start = os.path.join(root, directory)
    if os.path.isfile(start):
        candidates = [start]
    else:
        candidates = []
        for here, dirs, files in os.walk(start):
            dirs[:] = sorted(d for d in dirs if d != ".git" and (not default_skip or d not in SKIP_DIRS))
            candidates.extend(os.path.join(here, f) for f in sorted(files))
    for path in candidates:
        lang = LANGUAGES.get(os.path.splitext(path)[1])
        if not lang:
            continue
        rel = norm(os.path.relpath(path, root))
        if any(fnmatch.fnmatch(rel, pattern) for pattern in excludes):
            continue
        yield rel, lang


def check(root: str, apps: Sequence[str], adapters: Sequence[str], forbid: Sequence[str],
          excludes: Sequence[str], default_skip: bool = True) -> Tuple[List[Violation], int]:
    violations = []
    scanned = 0
    go_module = go_module_path(root)
    for app in apps:
        for rel, lang in source_files(app, root, excludes, default_skip):
            scanned += 1
            with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as handle:
                text = handle.read()
            for imp in PARSERS[lang](text):
                reason = check_import(rel, imp, lang, adapters, forbid, go_module)
                if reason:
                    violations.append(Violation(rel, imp.line, imp.spec, reason))
    return violations, scanned


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Report imports from the app (hexagon) into adapters or infrastructure packages.")
    parser.add_argument("--root", default=".", help="project root; other paths are relative to it (default: .)")
    parser.add_argument("--app", action="append", required=True, metavar="PATH",
                        help="directory holding the app; repeatable")
    parser.add_argument("--adapters", action="append", default=[], metavar="PATH",
                        help="adapter directory or configurator file the app must not import; repeatable")
    parser.add_argument("--forbid", action="append", default=[], metavar="PACKAGE",
                        help="package or module prefix the app must not import (e.g. express, sqlalchemy, "
                             "org.springframework); repeatable")
    parser.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                        help="glob relative to --root to skip, e.g. '**/*.test.ts'; repeatable")
    parser.add_argument("--no-default-skip", action="store_true",
                        help="also scan directories skipped by default (build, bin, vendor, dist, target, ...)")
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    baseline = parser.add_mutually_exclusive_group()
    baseline.add_argument("--write-baseline", metavar="FILE",
                          help="record today's violations in FILE and exit 0 (adopt in a legacy codebase)")
    baseline.add_argument("--baseline", metavar="FILE",
                          help="ignore violations recorded in FILE; fail only on new ones")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        parser.error("--root %s is not a directory" % args.root)
    for path in args.app:
        if not os.path.exists(os.path.join(root, path)):
            parser.error("--app %s does not exist under %s" % (path, root))
    if not args.adapters and not args.forbid:
        parser.error("give at least one --adapters or --forbid, or there is nothing to check")

    apps = [norm(p) for p in args.app]
    adapters = [norm(p) for p in args.adapters]
    for adapter in adapters:
        for app in apps:
            if inside(adapter, app) or inside(app, adapter):
                parser.error("--adapters %s overlaps --app %s" % (adapter, app))

    violations, scanned = check(root, apps, adapters, args.forbid, args.exclude, not args.no_default_skip)

    # Baseline entries omit line numbers, so unrelated edits that shift lines do not break them.
    def key(v):
        return {"file": v.file, "spec": v.spec, "reason": v.reason}

    if args.write_baseline:
        entries = sorted({tuple(key(v).items()) for v in violations})
        with open(args.write_baseline, "w", encoding="utf-8") as handle:
            json.dump({"version": 1, "violations": [dict(e) for e in entries]}, handle, indent=2)
            handle.write("\n")
        print("Wrote %d known violation(s) to %s. Pass --baseline %s to fail only on new ones."
              % (len(entries), args.write_baseline, args.write_baseline))
        return 0

    stale = 0
    if args.baseline:
        try:
            with open(args.baseline, encoding="utf-8") as handle:
                known = {tuple(sorted(e.items())) for e in json.load(handle)["violations"]}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
            parser.error("--baseline %s is not a baseline file written by --write-baseline (%s)"
                         % (args.baseline, err))
        current = {tuple(sorted(key(v).items())) for v in violations}
        stale = len(known - current)
        violations = [v for v in violations if tuple(sorted(key(v).items())) not in known]

    if args.json:
        print(json.dumps({"scanned": scanned, "violations": [v._asdict() for v in violations],
                          "fixed_since_baseline": stale}, indent=2))
    else:
        for v in violations:
            print("%s:%d: imports '%s', %s" % (v.file, v.line, v.spec, v.reason))
        if violations:
            print("\n%d violation(s) in %d file(s) scanned. The app must not depend on adapters or "
                  "infrastructure; depend on a port the app owns instead." % (len(violations), scanned))
        else:
            print("OK: %d file(s) scanned, the app depends on no adapter or forbidden package." % scanned)
        if stale:
            print("%d baseline violation(s) are fixed. Re-run with --write-baseline to lock in the "
                  "progress." % stale)
        if scanned == 0:
            print("warning: no source files found under --app", file=sys.stderr)
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
