#!/usr/bin/env python3
"""Find Decorator-pattern classes and the forwarding gaps compilers miss.

A decorator is recognized as a class whose constructor takes a value of a type
the class itself implements or extends (refactoring.guru's identification hint).
For each one, the script reports component methods the decorator does not
override although the component gives them a body: Java/C#/Kotlin default
interface methods, concrete methods of abstract or concrete base classes,
Python ABC/Protocol methods with a body. Calls to those methods run on the
decorator's inherited code instead of reaching the wrapped object.

It also warns when a decorator extends the concrete class it wraps, so every
method it does not override silently acts on the decorator, not the wrappee.

Languages: Python (via ast), Java, Kotlin, C#, TypeScript/JavaScript (via a
tolerant parser: it reads declarations, not full grammar). Types are matched by
simple name across the scanned files only.

Standard library only, Python 3.8+.
Exit codes: 0 by default; 1 with --fail when a warning remains; 2 on bad arguments.
"""

import argparse
import ast
import fnmatch
import hashlib
import json
import os
import re
import sys
from typing import Dict, Iterator, List, NamedTuple, Optional, Sequence, Set, Tuple

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", "target",
    "bin", "obj", "vendor", ".next", ".gradle", ".idea", ".vscode", "coverage",
    ".claude", ".agents", ".cursor", ".codex", ".gemini", ".windsurf",
}
LANGS = {".py": "python", ".java": "java", ".kt": "kotlin", ".cs": "csharp",
         ".ts": "ts", ".tsx": "ts", ".mts": "ts", ".js": "ts", ".mjs": "ts", ".jsx": "ts"}
OBJECT_METHODS = {"equals", "hashCode", "toString", "finalize", "clone", "Equals", "GetHashCode", "ToString",
                  "Finalize", "constructor"}
PY_DUNDERS_FORWARDED = {"__call__", "__iter__", "__len__", "__contains__", "__getitem__", "__setitem__",
                        "__enter__", "__exit__", "__aenter__", "__aexit__", "__aiter__", "__anext__", "__next__"}
SELF = os.path.realpath(__file__)


class Method(NamedTuple):
    name: str
    has_body: bool


class TypeDecl(NamedTuple):
    name: str
    kind: str            # "class", "abstract", "interface"
    file: str
    line: int
    supers: Tuple[str, ...]
    methods: Dict[str, Method]
    ctor_types: Tuple[str, ...]
    forwards_all: Tuple[str, ...]   # supertypes fully delegated (Kotlin `by`, Python __getattr__ -> "*")
    lang: str


class Finding(NamedTuple):
    level: str           # "warning" or "info"
    file: str
    line: int
    decorator: str
    component: str
    message: str
    fingerprint: str


# ---------------------------------------------------------------- Python

def py_name(node: Optional[ast.AST]) -> Optional[str]:
    if node is None:
        return None
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):          # Generic[T], Optional[X] -> base name
        return py_name(node.value)
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value.split("[")[0].split(".")[-1].strip()
    return None


def py_has_body(fn: ast.AST) -> bool:
    body = [s for s in fn.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    if not body:
        return False
    if len(body) == 1 and isinstance(body[0], ast.Pass):
        return False
    if len(body) == 1 and isinstance(body[0], ast.Raise):
        exc = body[0].exc
        name = py_name(exc.func if isinstance(exc, ast.Call) else exc)
        if name == "NotImplementedError":
            return False
    return True


def py_is_abstract(fn: ast.AST) -> bool:
    return any(py_name(d) in ("abstractmethod", "abstractproperty") for d in fn.decorator_list)


def parse_python(rel: str, text: str) -> List[TypeDecl]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    decls = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        supers = tuple(n for n in (py_name(b) for b in node.bases) if n and n not in ("object", "Generic"))
        methods = {}
        ctor_types: Tuple[str, ...] = ()
        forwards = ()
        abstract = any(s in ("ABC", "Protocol") for s in supers)
        for item in node.body:
            if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if item.name == "__init__":
                args = item.args.args[1:] + item.args.kwonlyargs
                ctor_types = tuple(t for t in (py_name(a.annotation) for a in args) if t)
            elif item.name == "__getattr__":
                forwards = ("*",)
            if item.name.startswith("_") and item.name not in PY_DUNDERS_FORWARDED:
                continue
            if py_is_abstract(item):
                abstract = True
            methods[item.name] = Method(item.name, py_has_body(item) and not py_is_abstract(item))
        kind = "interface" if "Protocol" in supers else ("abstract" if abstract else "class")
        decls.append(TypeDecl(node.name, kind, rel, node.lineno, supers, methods, ctor_types, forwards, "python"))
    return decls


# ---------------------------------------------------------------- brace languages

def strip_comments_and_strings(text: str) -> str:
    """Blank comments and string contents, keeping offsets and newlines."""
    out = list(text)
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j == -1 else j
            for k in range(i, j):
                out[k] = " "
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j == -1 else j + 2
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
        elif c in "\"'`":
            triple = text.startswith(c * 3, i) and c == '"'
            end = c * 3 if triple else c
            j = i + len(end)
            while j < n and not text.startswith(end, j):
                if text[j] == "\\":
                    j += 1
                elif text[j] == "\n" and c != "`" and not triple:
                    break
                j += 1
            for k in range(i + len(end), min(j, n)):
                if out[k] != "\n":
                    out[k] = " "
            i = j + len(end)
        else:
            i += 1
    return "".join(out)


def match_brace(code: str, open_at: int) -> int:
    depth = 0
    for i in range(open_at, len(code)):
        if code[i] == "{":
            depth += 1
        elif code[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(code) - 1


def flatten(body: str) -> str:
    """Keep only depth-0 text of a class body; nested blocks become '{}'."""
    out, depth = [], 0
    for c in body:
        if c == "{":
            if depth == 0:
                out.append("{")
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                out.append("}")
        elif depth == 0:
            out.append(c)
    return "".join(out)


def split_top(s: str, sep: str = ",") -> List[str]:
    parts, depth, cur = [], 0, []
    for c in s:
        if c in "<([":
            depth += 1
        elif c in ">)]":
            depth -= 1
        if c == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    if "".join(cur).strip():
        parts.append("".join(cur))
    return parts


def base_name(t: str) -> str:
    t = re.sub(r"<.*", "", t.strip())
    t = re.sub(r"\(.*", "", t)
    t = t.replace("?", "").replace("[]", "").strip()
    return t.split(".")[-1].split()[-1] if t.split() else ""


def param_types(params: str, lang: str) -> Tuple[str, ...]:
    types = []
    for p in split_top(params):
        p = re.sub(r"@\w+(\([^)]*\))?", " ", p).strip()      # annotations
        p = p.split("=")[0].strip()                          # default values
        if not p:
            continue
        if lang in ("ts", "kotlin"):
            if ":" not in p:
                continue
            t = p.split(":", 1)[1]
        else:                                                 # Java, C#: "final Type name"
            words = re.sub(r"\b(final|readonly|in|out|ref|params|this)\b", " ", p).split()
            if len(words) < 2:
                continue
            t = " ".join(words[:-1])
        name = base_name(t)
        if name:
            types.append(name)
    return tuple(types)


DECL = re.compile(
    r"(?P<mods>(?:\b(?:public|private|protected|internal|abstract|final|static|sealed|open|data|partial|export|"
    r"default|declare|non-sealed|inner)\s+)*)"
    r"\b(?P<kind>class|interface|record|struct)\s+(?P<name>[A-Za-z_]\w*)\s*(?P<generics><[^{(]*?>)?\s*"
    r"(?P<ctor>\((?P<ctorparams>[^)]*)\))?\s*"
    r"(?P<heritage>(?:extends|implements|:)[^{;]*)?\{")

METHOD = re.compile(
    r"(?P<prefix>[^;{}]*?)\b(?P<name>[A-Za-z_]\w*)\s*(?:<[^>(]*>)?\s*\((?P<params>[^()]*(?:\([^()]*\)[^()]*)*)\)"
    r"\s*(?::\s*[^;{=\n(]+?)?\s*(?:throws\s+[^;{]+?)?\s*(?P<end>\{\}|;|=>|=)")
NOT_METHODS = {"if", "for", "while", "switch", "catch", "return", "new", "synchronized", "using", "lock",
               "foreach", "when", "super", "this", "base", "init", "typeof", "sizeof", "nameof",
               "fun"}
KOTLIN_ACCESSORS = {"get", "set"}   # `get() = field` is a property accessor in Kotlin, a method elsewhere


def parse_braces(rel: str, text: str, lang: str) -> List[TypeDecl]:
    code = strip_comments_and_strings(text)
    decls = []
    for m in DECL.finditer(code):
        name = m.group("name")
        open_at = m.end() - 1
        body = flatten(code[open_at + 1:match_brace(code, open_at)])
        mods = m.group("mods") or ""
        kind = "interface" if m.group("kind") == "interface" else ("abstract" if "abstract" in mods else "class")

        heritage = (m.group("heritage") or "").strip()
        heritage = re.sub(r"\bwhere\b.*", "", heritage)
        supers, forwards = [], []
        for part in re.split(r"\b(?:extends|implements)\b|^:", heritage):
            for item in split_top(part.lstrip(":")):
                item = item.strip()
                if not item:
                    continue
                delegated = re.match(r"(.+?)\s+by\s+\w+", item)          # Kotlin `Repo by inner`
                type_name = base_name(delegated.group(1) if delegated else item)
                if type_name:
                    supers.append(type_name)
                    if delegated:
                        forwards.append(type_name)

        ctor_types = param_types(m.group("ctorparams") or "", lang) if m.group("ctor") else ()
        methods = {}
        for mm in METHOD.finditer(body):
            mname, prefix = mm.group("name"), mm.group("prefix")
            if mname in NOT_METHODS or (lang == "kotlin" and mname in KOTLIN_ACCESSORS) or "=" in prefix or re.search(r"\bnew\s*$", prefix):
                continue
            if mname == name or mname == "constructor" or mname == "init":
                ctor_types = ctor_types + param_types(mm.group("params"), lang)
                continue
            if re.search(r"\b(static|private)\b", prefix) or mname in OBJECT_METHODS:
                continue
            if lang == "kotlin" and not re.search(r"\bfun\b", prefix):
                continue
            end = mm.group("end")
            has_body = end in ("{}", "=>", "=") and "abstract" not in prefix
            methods[mname] = Method(mname, has_body)
        line = code.count("\n", 0, m.start("kind")) + 1
        decls.append(TypeDecl(name, kind, rel, line, tuple(supers), methods, ctor_types, tuple(forwards), lang))
    return decls


# ---------------------------------------------------------------- analysis

def walk(root: str, excludes: Sequence[str], default_skip: bool = True) -> Iterator[Tuple[str, str]]:
    for here, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != ".git" and (not default_skip or d not in SKIP_DIRS))
        for f in sorted(files):
            lang = LANGS.get(os.path.splitext(f)[1])
            path = os.path.join(here, f)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if not lang or os.path.realpath(path) == SELF or any(fnmatch.fnmatch(rel, p) for p in excludes):
                continue
            yield rel, lang


def ancestors(name: str, types: Dict[str, List[TypeDecl]], seen: Optional[Set[str]] = None) -> List[str]:
    seen = set() if seen is None else seen
    out = []
    for decl in types.get(name, []):
        for s in decl.supers:
            if s not in seen:
                seen.add(s)
                out.append(s)
                out.extend(ancestors(s, types, seen))
    return out


def fingerprint(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def analyse(decls: Sequence[TypeDecl]) -> List[Finding]:
    types: Dict[str, List[TypeDecl]] = {}
    for d in decls:
        types.setdefault(d.name, []).append(d)
    findings = []
    for d in decls:
        lineage = [d.name] + ancestors(d.name, types)
        component = next((t for t in d.ctor_types if t in lineage and t != d.name), None)
        if component is None:
            continue
        comp_decls = [c for c in types.get(component, []) if c.lang == d.lang] or types.get(component, [])
        comp_lineage = [component] + ancestors(component, types)

        if "*" in d.forwards_all or component in d.forwards_all:
            findings.append(Finding("info", d.file, d.line, d.name, component,
                                    "decorates %s; forwards everything by delegation" % component,
                                    fingerprint("info", d.file, d.name, component)))
            continue

        # Methods the component side provides, with whether a body exists there.
        comp_methods: Dict[str, Method] = {}
        for t in reversed(comp_lineage):
            for c in types.get(t, []):
                if c.lang == d.lang:
                    comp_methods.update(c.methods)
        # Methods the decorator side defines: the decorator itself, plus ancestors that also wrap the component
        # (a base decorator that forwards). A method inherited from any other decorator-side ancestor, such as a
        # convenience base class with a no-op body, runs on the decorator, not the wrapped object.
        own: Set[str] = set()
        inherited: Dict[str, str] = {}
        for t in lineage:
            if t in comp_lineage:
                continue
            for c in types.get(t, []):
                if c.lang != d.lang:
                    continue
                forwards_all = "*" in c.forwards_all or component in c.forwards_all
                wraps = t == d.name or forwards_all or any(x in comp_lineage for x in c.ctor_types)
                if wraps:
                    own.update(c.methods)
                    if forwards_all:
                        own.update(comp_methods)
                else:
                    for name in c.methods:
                        inherited.setdefault(name, t)

        gaps = sorted(m.name for m in comp_methods.values()
                      if m.name not in own and (m.has_body or m.name in inherited))
        known = bool(comp_decls)
        concrete = any(c.kind == "class" for c in comp_decls)
        extends_concrete = concrete and component in d.supers

        if extends_concrete:
            findings.append(Finding(
                "warning", d.file, d.line, d.name, component,
                "extends the concrete class %s it wraps; methods it does not override (%s) run on the decorator "
                "itself, not the wrapped object. Implement a shared interface instead."
                % (component, ", ".join(gaps) or "none today, but any added later"),
                fingerprint("concrete", d.file, d.name, component)))
        elif gaps:
            findings.append(Finding(
                "warning", d.file, d.line, d.name, component,
                "does not forward %s: %s has a default or inherited body there, so calls skip the wrapped "
                "object. Override and delegate each one (or document why not)." % (
                    ", ".join("%s (inherited from %s)" % (g, inherited[g]) if g in inherited else g for g in gaps),
                    "the decorator's base class" if all(g in inherited for g in gaps) else component),
                fingerprint("gaps", d.file, d.name, component, ",".join(gaps))))
        else:
            total = len(comp_methods)
            findings.append(Finding(
                "info", d.file, d.line, d.name, component,
                ("decorates %s; %d component method(s), no forwarding gaps" % (component, total)) if known
                else "decorates %s (declared outside the scanned files; not checked)" % component,
                fingerprint("info", d.file, d.name, component)))
    return findings


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Find Decorator-pattern classes and their forwarding gaps.")
    parser.add_argument("--root", default=".", help="directory to scan (default: .)")
    parser.add_argument("--exclude", action="append", default=[], metavar="GLOB", help="glob to skip; repeatable")
    parser.add_argument("--no-default-skip", action="store_true",
                        help="also scan directories skipped by default (build, bin, vendor, dist, target, ...)")
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    parser.add_argument("--warnings-only", action="store_true", help="omit the inventory of healthy decorators")
    parser.add_argument("--fail", action="store_true", help="exit 1 if any warning remains")
    baseline = parser.add_mutually_exclusive_group()
    baseline.add_argument("--write-baseline", metavar="FILE", help="record today's warnings in FILE and exit 0")
    baseline.add_argument("--baseline", metavar="FILE", help="ignore warnings recorded in FILE")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        parser.error("--root %s is not a directory" % args.root)

    decls: List[TypeDecl] = []
    scanned = 0
    for rel, lang in walk(root, args.exclude, not args.no_default_skip):
        try:
            with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as handle:
                text = handle.read()
        except OSError:
            continue
        scanned += 1
        decls.extend(parse_python(rel, text) if lang == "python" else parse_braces(rel, text, lang))
    findings = analyse(decls)

    if args.write_baseline:
        keys = sorted({f.fingerprint for f in findings if f.level == "warning"})
        with open(args.write_baseline, "w", encoding="utf-8") as handle:
            json.dump({"version": 1, "fingerprints": keys}, handle, indent=2)
            handle.write("\n")
        print("Wrote %d known warning(s) to %s." % (len(keys), args.write_baseline))
        return 0

    fixed = 0
    if args.baseline:
        try:
            with open(args.baseline, encoding="utf-8") as handle:
                known = set(json.load(handle)["fingerprints"])
        except (OSError, ValueError, KeyError, TypeError) as err:
            parser.error("--baseline %s is not a file written by --write-baseline (%s)" % (args.baseline, err))
        current = {f.fingerprint for f in findings if f.level == "warning"}
        fixed = len(known - current)
        findings = [f for f in findings if f.level != "warning" or f.fingerprint not in known]

    if args.warnings_only:
        findings = [f for f in findings if f.level == "warning"]
    findings.sort(key=lambda f: (f.level != "warning", f.file, f.line))
    warnings = sum(1 for f in findings if f.level == "warning")

    if args.json:
        print(json.dumps({"scanned": scanned, "findings": [f._asdict() for f in findings],
                          "fixed_since_baseline": fixed}, indent=2))
    else:
        for f in findings:
            print("%s %s:%d %s: %s" % (f.level.upper(), f.file, f.line, f.decorator, f.message))
        decorators = len({(f.file, f.decorator) for f in findings})
        print("\n%d file(s) scanned, %d decorator(s) listed, %d warning(s)." % (scanned, decorators, warnings))
        if fixed:
            print("%d baseline warning(s) are fixed. Re-run with --write-baseline to lock in the progress." % fixed)
    return 1 if args.fail and warnings else 0


if __name__ == "__main__":
    sys.exit(main())
