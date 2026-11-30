#!/usr/bin/env python3
"""Audit a repository for likely Twelve-Factor App violations.

Scans source and config files and reports findings grouped by factor. Each
finding is a "violation" (very likely wrong) or a "check" (a heuristic hint to
confirm by reading the code). Matched secret values are never printed.

The script sees files only. Factors that depend on the deploy pipeline,
platform, or team process need a manual review (see FACTORS.md).

Standard library only, Python 3.8+.
Exit codes: 0 by default; 1 when --fail-on is given and a finding at that level
or above remains; 2 on bad arguments.
"""

import argparse
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from typing import Callable, Dict, Iterator, List, NamedTuple, Optional, Sequence, Tuple

FACTORS = {
    "I": "Codebase", "II": "Dependencies", "III": "Config", "IV": "Backing services",
    "V": "Build, release, run", "VI": "Processes", "VII": "Port binding", "VIII": "Concurrency",
    "IX": "Disposability", "X": "Dev/prod parity", "XI": "Logs", "XII": "Admin processes",
}
MANUAL = {
    "I": "Can every running instance be traced to one commit of this repo? Is code shared by copying between repos?",
    "V": "Is the same artifact promoted from staging to production? Does rollback rebuild anything?",
    "X": "How long does a merged change take to reach production? Do staging and production run the same service versions?",
    "XII": "Do migrations and one-off scripts ship in this repo and run from the deployed release and its config?",
}
SEVERITY = {"check": 1, "violation": 2}

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", "env", ".tox",
    "dist", "build", "target", "bin", "obj", "vendor", ".next", ".nuxt", ".turbo", ".gradle",
    ".idea", ".vscode", "coverage", ".terraform", ".pytest_cache", ".mypy_cache",
    # Agent skill folders: installed skills (including this one) are not the app.
    ".claude", ".agents", ".cursor", ".codex", ".gemini", ".windsurf",
}
SELF = os.path.realpath(__file__)
CODE_EXT = {".py", ".rb", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".go", ".java", ".kt",
            ".kts", ".scala", ".cs", ".php", ".rs", ".ex", ".exs", ".clj", ".groovy", ".swift"}
CONFIG_EXT = {".yml", ".yaml", ".json", ".toml", ".ini", ".cfg", ".conf", ".properties", ".xml",
              ".env", ".tf", ".hcl", ".sh", ".bash", ".ps1"}
CONFIG_NAMES = {"dockerfile", "procfile", "makefile", "docker-compose.yml", "compose.yml", ".env"}
MAX_BYTES = 1_000_000

MANIFESTS = {
    "package.json": ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock"),
    "pyproject.toml": ("poetry.lock", "uv.lock", "pdm.lock", "Pipfile.lock", "requirements.txt"),
    "Pipfile": ("Pipfile.lock",),
    "requirements.txt": (),
    "setup.py": (),
    "go.mod": ("go.sum",),
    "Gemfile": ("Gemfile.lock",),
    "Cargo.toml": ("Cargo.lock",),
    "composer.json": ("composer.lock",),
    "mix.exs": ("mix.lock",),
    "pom.xml": (),
    "build.gradle": ("gradle.lockfile",),
    "build.gradle.kts": ("gradle.lockfile",),
    "deps.edn": (),
    "Package.swift": ("Package.resolved",),
}


class Finding(NamedTuple):
    rule: str
    factor: str
    severity: str
    file: str
    line: int
    message: str
    fix: str
    fingerprint: str  # stable across line shifts; hashes the match, never stores it


class Rule(NamedTuple):
    id: str
    factor: str
    severity: str
    message: str
    fix: str
    pattern: "re.Pattern"
    applies: Callable[[str], bool]   # rel path -> bool
    skip_tests: bool = True
    secret: bool = False             # never echo the matched text


# ---------------------------------------------------------------- file classes

def kind(rel: str) -> str:
    base = os.path.basename(rel).lower()
    ext = os.path.splitext(base)[1]
    if ext in CODE_EXT:
        return "code"
    if ext in CONFIG_EXT or base in CONFIG_NAMES or base.startswith("dockerfile") or base.startswith(".env"):
        return "config"
    return "other"


def is_test(rel: str) -> bool:
    parts = rel.lower().split("/")
    if any(p in ("test", "tests", "spec", "specs", "__tests__", "testdata", "fixtures", "e2e") for p in parts[:-1]):
        return True
    name = parts[-1]
    return bool(re.match(r"(test_.*|.*_test\.\w+|.*_spec\.\w+|.*\.(test|spec)\.\w+|tests?\.\w+|"
                         r"conftest\.py|.*Tests?\.(java|kt|cs|scala|swift))$", name))


def is_example(rel: str) -> bool:
    return bool(re.search(r"(example|sample|template|dist|default)", os.path.basename(rel).lower()))


def code(rel: str) -> bool:
    return kind(rel) == "code"


def code_or_config(rel: str) -> bool:
    return kind(rel) in ("code", "config") and not is_example(rel)


def is_local_compose(rel: str) -> bool:
    return bool(re.match(r"(docker-)?compose([.-][\w.-]+)?\.ya?ml$", os.path.basename(rel).lower()))


def secret_targets(rel: str) -> bool:
    # Local-only compose files routinely carry throwaway dev passwords.
    return code_or_config(rel) and not is_local_compose(rel)


def startup_files(rel: str) -> bool:
    base = os.path.basename(rel).lower()
    return base == "procfile" or base.startswith("dockerfile") or base in ("entrypoint.sh", "start.sh", "run.sh")


def shell_files(rel: str) -> bool:
    return os.path.splitext(rel)[1] in (".sh", ".bash", ".ps1") or os.path.basename(rel).lower() == "makefile"


def build_files(rel: str) -> bool:
    return os.path.basename(rel) in ("pom.xml", "build.gradle", "build.gradle.kts")


def infra_files(rel: str) -> bool:
    return kind(rel) in ("config", "code")


# ---------------------------------------------------------------- rules

ENV_NAMES = r"(?:production|prod|staging|stage|qa|uat|development|dev)"
INSTALL = (r"\b(?:npm|yarn|pnpm)\s+(?:install|ci)\b|\bpip3?\s+install\b|\bbundle\s+install\b|"
           r"\bcomposer\s+install\b|\bgo\s+get\b")

MIGRATE = (r"(?:manage\.py\s+migrate|alembic\s+upgrade|(?:rails|rake)\s+db:migrate|flyway\b[^\n]*\bmigrate|"
           r"prisma\s+migrate\s+deploy|knex\s+migrate|sequelize\s+db:migrate|liquibase\b[^\n]*\bupdate|"
           r"\bmix\s+ecto\.migrate|\bgoose\b[^\n]*\bup\b)")
MIGRATE_FIX = ("Run migrations once per release as a one-off or release-phase process (factor XII). In a start "
               "command every instance runs them, and replicas race.")

RULES = [
    Rule("III-private-key", "III", "violation", "Private key committed to the repository",
         "Remove it, rotate the key, and supply it from the platform's secret store.",
         re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED |PGP )?PRIVATE KEY( BLOCK)?-----"),
         lambda r: True, skip_tests=False, secret=True),
    Rule("III-aws-key", "III", "violation", "AWS access key ID in a file",
         "Rotate the key; use workload identity or a secret from the environment.",
         re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), lambda r: True, skip_tests=False, secret=True),
    Rule("III-secret-literal", "III", "violation", "Credential-like value written as a literal",
         "Read it from config (env var or mounted secret); rotate it if it was ever real.",
         re.compile(r"""(?i)\b[\w.-]*(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?key|auth[_-]?token|"""
                    r"""client[_-]?secret|private[_-]?key)\b['"]?\s*[:=]>?\s*['"](?!\$\{|\{\{|<|%\(|changeme|"""
                    r"""password|secret|example|xxx|\*\*\*)[^'"\s]{8,}['"]"""),
         secret_targets, secret=True),
    Rule("III-credential-url", "III", "violation", "Connection string with an embedded password",
         "Move the whole URL into config, e.g. DATABASE_URL.",
         re.compile(r"""\b[a-z][a-z0-9+.-]*://[^/\s:@'"`$]+:(?!\$\{|\{\{|<|password\b)[^/\s@'"`]{3,}@[^\s'"`]+"""),
         secret_targets, secret=True),
    Rule("III-env-branching", "III", "check", "Behaviour branches on a named environment",
         "Replace the branch with the specific setting it stands for (a flag or value in config).",
         re.compile(r"""(?i)(?:\b(?:NODE_ENV|RAILS_ENV|RACK_ENV|APP_ENV|FLASK_ENV|DJANGO_ENV|MIX_ENV|"""
                    r"""ASPNETCORE_ENVIRONMENT|ENVIRONMENT|ENV|STAGE)\b['"\])]*\s*(?:===?|!==?|\.equals\(|"""
                    r"""\bis\b|\bin\b)\s*\(?\s*['"]""" + ENV_NAMES + r"""['"])|"""
                    r"""\bRails\.env\.(?:production|staging|development)\?"""),
         code),
    Rule("IV-hardcoded-host", "IV", "check", "Backing-service address written into code",
         "Read the resource handle from config (one URL variable per service).",
         re.compile(r"""['"`](?:[a-z][a-z0-9+.-]*://)?(?:[^@/'"`\s]*@)?(?:localhost|127\.0\.0\.1)(?::\d{2,5})"""),
         code),
    Rule("II-shell-out", "II", "check", "Shells out to a system tool the host may not have",
         "Install the tool in the build artifact (vendor it) or use a library.",
         re.compile(r"""(?:subprocess\.\w+|os\.(?:system|popen)|\bexec(?:Sync|File|FileSync)?|\bspawn(?:Sync)?|"""
                    r"""Runtime\.getRuntime\(\)\.exec|exec\.Command|Process\.Start|shell_exec|\bsystem|"""
                    r"""ProcessBuilder)\s*\(\s*\[?\s*['"](?:curl|wget|convert|magick|identify|ffmpeg|ffprobe|"""
                    r"""gs|ghostscript|pdftotext|pdftk|wkhtmltopdf|libreoffice|soffice|imagemagick|git|zip|"""
                    r"""unzip|tar|openssl|rsync|psql|mysql|pg_dump)\b"""),
         code),
    Rule("V-install-at-start", "V", "violation", "Dependencies installed when the process starts",
         "Install during the build stage; the run stage should only start the release.", re.compile(INSTALL, re.I),
         lambda r: os.path.basename(r).lower() in ("procfile", "entrypoint.sh", "docker-entrypoint.sh", "start.sh",
                                                   "run.sh"),
         skip_tests=False),
    Rule("V-install-at-start", "V", "violation", "Dependencies installed by the container's start command",
         "Install during the build stage; the run stage should only start the release.", re.compile(r"""(?im)^\s*(?:CMD|ENTRYPOINT)\b[^\n]*(?:""" + INSTALL + r""")"""),
         lambda r: os.path.basename(r).lower().startswith("dockerfile"), skip_tests=False),
    Rule("V-install-at-start", "V", "violation", "Dependencies installed by the start script",
         "Install during the build stage; the run stage should only start the release.", re.compile(r"""["'](?:start|serve)["']\s*:\s*["'][^"']*(?:""" + INSTALL + r""")"""),
         lambda r: os.path.basename(r) == "package.json", skip_tests=False),
    Rule("V-migrate-at-start", "V", "check", "Migrations run by the container's start command",
         MIGRATE_FIX, re.compile(r"(?im)^\s*(?:CMD|ENTRYPOINT)\b[^\n]*" + MIGRATE),
         lambda r: os.path.basename(r).lower().startswith("dockerfile"), skip_tests=False),
    Rule("V-migrate-at-start", "V", "check", "Migrations run by the start script",
         MIGRATE_FIX, re.compile(r"(?m)^(?![ \t]*#)[^\n]*" + MIGRATE),
         lambda r: os.path.basename(r).lower() in ("entrypoint.sh", "docker-entrypoint.sh", "start.sh", "run.sh"),
         skip_tests=False),
    Rule("V-migrate-at-start", "V", "check", "Migrations run by a web or worker process type",
         MIGRATE_FIX,
         re.compile(r"(?im)^\s*(?:web|worker)\s*:[^\n]*" + MIGRATE),
         lambda r: os.path.basename(r).lower() == "procfile", skip_tests=False),
    Rule("V-git-pull-deploy", "V", "check", "Deploy step pulls code onto a server",
         "Build an immutable artifact in CI and release that; never mutate code in place.",
         re.compile(r"(?m)^(?![ \t]*#)[^\n#]*\bgit\s+(?:pull|fetch\b[^\n#]*&&\s*git\s+(?:reset|checkout))\b"), shell_files, skip_tests=False),
    Rule("VI-sticky-session", "VI", "check", "Load-balancer session affinity (sticky sessions)",
         "Move session state to a shared store, then remove affinity.",
         re.compile(r"""(?i)\bip_hash\b|sessionAffinity\s*:\s*ClientIP|(?<![\w-])sticky[_-]?sessions?\b|"""
                    r"""stickiness\s*[{:=]|affinity\s*[:=]\s*['"]?cookie|\bsticky\s+cookie\b"""),
         infra_files, skip_tests=False),
    Rule("VI-local-session-store", "VI", "check", "Sessions kept in process memory or on local disk",
         "Use a shared, time-expiring store (Redis, Memcached, database) or signed stateless tokens.",
         re.compile(r"""\bnew\s+(?:session\.)?MemoryStore\b|django\.contrib\.sessions\.backends\.(?:file|cache)\b|"""
                    r"""session\.save_handler\s*=\s*files|SESSION_TYPE['"]?\s*[:=]\s*['"]filesystem|"""
                    r"""store-type\s*[:=]\s*none\b"""),
         code_or_config),
    Rule("VII-hardcoded-port", "VII", "check", "Listening port written into code",
         "Read the port from config (e.g. PORT) and bind to it.",
         re.compile(r"""\.listen\(\s*\d{2,5}\s*[,)]|\bapp\.run\([^)]*\bport\s*=\s*\d{2,5}|"""
                    r"""ListenAndServe(?:TLS)?\(\s*['"][^'"]*:\d{2,5}['"]|\.UseUrls\(\s*['"]https?://[^'"]*:\d{2,5}|"""
                    r"""\bport\s*\(\s*\d{2,5}\s*\)"""),
         code),
    Rule("VII-war-packaging", "VII", "check", "Packaged as a WAR for an external app server",
         "Embed the server (e.g. Spring Boot, Jetty) so the artifact binds its own port.",
         re.compile(r"""<packaging>\s*war\s*</packaging>|^\s*(?:apply\s+plugin\s*:\s*['"]war['"]|id\s*\(?\s*['"]war['"])"""),
         build_files, skip_tests=False),
    Rule("VIII-daemonize", "VIII", "check", "Process daemonizes or manages a PID file",
         "Run in the foreground and let the platform or process manager supervise it.",
         re.compile(r"""(?i)\bdaemonize\s*[:=(]\s*(?:true|1|yes)\b|--daemon(?:ize)?\b|\bpid_?file\s*[:=(]|"""
                    r"""\bnohup\b[^\n]*&\s*$|\bstart-stop-daemon\b|os\.fork\(\)[^\n]*setsid"""),
         lambda r: kind(r) in ("code", "config"), skip_tests=False),
    Rule("XI-log-file", "XI", "check", "App writes or rotates its own log files",
         "Write an unbuffered event stream to stdout; let the platform route and store it.",
         re.compile(r"""\b(?:logging\.)?(?:Rotating|TimedRotating|Watched)?FileHandler\(|transports\.File\b|"""
                    r"""\b(?:Rolling)?FileAppender\b|WriteTo\.File\(|\blogrotate\b|\blog_?file\s*[:=(]\s*['"][^'"]+['"]|"""
                    r"""\bfilename\s*[:=]\s*['"][^'"]+\.log['"]|['"][^'"\s]+\.log['"]\s*[,)]"""),
         code_or_config),
]


# ---------------------------------------------------------------- scanning

def walk(root: str, excludes: Sequence[str], default_skip: bool = True) -> Iterator[str]:
    for here, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d != ".git" and (not default_skip or d not in SKIP_DIRS))
        for name in sorted(files):
            rel = os.path.relpath(os.path.join(here, name), root).replace(os.sep, "/")
            if any(fnmatch.fnmatch(rel, p) for p in excludes):
                continue
            if os.path.realpath(os.path.join(here, name)) == SELF:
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
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


def fingerprint(rule: str, rel: str, text: str) -> str:
    return hashlib.sha256(("%s|%s|%s" % (rule, rel, text.strip())).encode()).hexdigest()[:16]


def scan_rules(root: str, files: Sequence[str]) -> List[Finding]:
    findings = []
    for rel in files:
        candidates = [r for r in RULES if r.applies(rel) and not (r.skip_tests and is_test(rel))]
        if not candidates:
            continue
        text = read_text(os.path.join(root, rel))
        if text is None:
            continue
        for rule in candidates:
            for match in rule.pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                findings.append(Finding(rule.id, rule.factor, rule.severity, rel, line, rule.message,
                                        rule.fix, fingerprint(rule.id, rel, match.group(0))))
    return findings


OTHER_VCS_MARKERS = (".hg", ".svn", ".p4config", "$tf", ".tf", "CVS", ".bzr", ".fossil")


def git_tracked(root: str) -> Tuple[str, Optional[List[str]]]:
    """Return ("ok", files), ("no-git", None) when git is not installed, or ("not-repo", None)."""
    try:
        out = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, timeout=30)
    except OSError:
        return "no-git", None
    except subprocess.SubprocessError:
        return "not-repo", None
    if out.returncode != 0:
        return "not-repo", None
    return "ok", [p for p in out.stdout.decode("utf-8", "replace").split("\0") if p]


def has_other_vcs(root: str) -> bool:
    here = root
    while True:
        if any(os.path.exists(os.path.join(here, m)) for m in OTHER_VCS_MARKERS + (".git",)):
            return True
        parent = os.path.dirname(here)
        if parent == here:
            return False
        here = parent


def project_findings(root: str, files: Sequence[str]) -> List[Finding]:
    findings = []

    def add(rule, factor, severity, rel, message, fix):
        findings.append(Finding(rule, factor, severity, rel, 0, message, fix, fingerprint(rule, rel, "")))

    status, tracked = git_tracked(root)
    if status != "ok" and not has_other_vcs(root):
        add("I-no-vcs", "I", "check", ".", "No version control detected (looked for git, hg, svn, Perforce, TFVC, "
            "CVS, Bazaar, Fossil)", "Track the app in a version control system; deploy only from it.")
    if tracked is None:
        # Cannot tell which files are committed: flag env files that exist so a person can confirm.
        for rel in files:
            base = os.path.basename(rel)
            if re.fullmatch(r"\.env(\.[\w-]+)?", base) and not re.search(r"example|sample|template|dist|defaults?$",
                                                                       base):
                add("III-env-file-committed", "III", "check", rel,
                    "Environment file present (%s; cannot tell if it is committed)"
                    % ("git not installed" if status == "no-git" else "not a git repository"),
                    "Make sure it is not in version control; keep a placeholder .env.example instead.")

    for rel in tracked or []:
        base = os.path.basename(rel)
        if re.fullmatch(r"\.env(\.[\w-]+)?", base) and not re.search(r"example|sample|template|dist|defaults?$", base):
            add("III-env-file-committed", "III", "violation", rel, "Environment file committed to the repository",
                "Untrack it (keep a placeholder .env.example), rotate any secrets it held, and set values per deploy.")

    dirs_with = {}
    for rel in files:
        dirs_with.setdefault(os.path.dirname(rel), set()).add(os.path.basename(rel))

    manifests = [(d, m) for d, names_here in dirs_with.items() for m in MANIFESTS if m in names_here]
    if not manifests:
        add("II-no-manifest", "II", "violation", ".", "No dependency manifest found",
            "Declare every dependency in the ecosystem's manifest (package.json, pyproject.toml, go.mod, ...).")
    for directory, manifest in manifests:
        locks = MANIFESTS[manifest]
        if locks and not any(lock in dirs_with[directory] for lock in locks):
            rel = (directory + "/" if directory else "") + manifest
            add("II-no-lockfile", "II", "check", rel, "Manifest without a lockfile",
                "Commit the lockfile so every build resolves identical versions.")

    for rel in files:
        if re.search(r"(?:^|/)(?:config/(?:environments/)?" + ENV_NAMES + r"\.\w+|settings[_.-]" + ENV_NAMES +
                     r"\.py|application-" + ENV_NAMES + r"\.(?:ya?ml|properties)|appsettings\.(?:Production|"
                     r"Staging|Development|QA)\.json|\.env\." + ENV_NAMES + r")$", rel, re.I):
            add("III-env-named-config", "III", "check", rel, "Config grouped into a named environment",
                "Replace per-environment files with granular settings supplied per deploy.")

    texts = {}
    for rel in files:
        if kind(rel) in ("code", "config") and not is_test(rel):
            text = read_text(os.path.join(root, rel))
            if text is not None:
                texts[rel] = text
    corpus_code = [t for r, t in texts.items() if kind(r) == "code"]

    signals = re.compile(r"SIGTERM|addShutdownHook|signal\.Notify|NotifyContext|process\.on\(\s*['\"]SIG|"
                         r"ApplicationStopping|IHostApplicationLifetime|@PreDestroy|graceful|Signal\.trap|"
                         r"trap\s*\(\s*['\"]TERM|tokio::signal|ctrl_c\(\)|enableShutdownHooks|lifespan", re.I)
    servers_or_workers = re.compile(r"\.listen\(|ListenAndServe|app\.run\(|uvicorn|gunicorn|createServer|"
                                    r"SpringApplication|WebApplication|consume\(|subscribe\(|worker", re.I)
    if corpus_code and any(servers_or_workers.search(t) for t in corpus_code) \
            and not any(signals.search(t) for t in texts.values()):
        add("IX-no-signal-handling", "IX", "check", ".", "No graceful-shutdown handling found",
            "Handle SIGTERM: stop accepting work, finish or return in-flight work, exit. (Some frameworks do this "
            "for you; confirm.)")

    sqlite = re.compile(r"\bsqlite3?\b|better-sqlite3|\bSQLite\b", re.I)
    server_db = re.compile(r"\b(?:postgres(?:ql)?|psycopg|\bpg\b|mysql|mariadb|mongodb|sqlserver|mssql|"
                           r"oracle|cockroach)\b", re.I)
    # Evidence of which databases a deploy uses lives in dependency manifests, config files and settings
    # modules, not in arbitrary code (which may merely mention database names).
    def declares_services(rel: str) -> bool:
        base = os.path.basename(rel)
        return (base in MANIFESTS or kind(rel) == "config"
                or bool(re.search(r"(settings|config|database|db)[\w.-]*\.\w+$", base, re.I)))
    evidence = {r: t for r, t in texts.items() if declares_services(r)}
    for rel in files:
        if os.path.basename(rel) in MANIFESTS and rel not in evidence:
            text = read_text(os.path.join(root, rel))
            if text is not None:
                evidence[rel] = text
    sqlite_files = [r for r, t in evidence.items() if sqlite.search(t)]
    if sqlite_files and any(server_db.search(t) for t in evidence.values()):
        add("X-sqlite-with-server-db", "X", "check", sqlite_files[0],
            "SQLite used alongside a server database (different backing services between deploys?)",
            "Use the same database type and version in every deploy, e.g. via containers locally.")
    return findings


# ---------------------------------------------------------------- reporting

def report_text(findings: Sequence[Finding], fixed: int, scanned: int) -> str:
    out = ["# Twelve-Factor audit", "", "%d file(s) scanned." % scanned, ""]
    by_factor: Dict[str, List[Finding]] = {}
    for f in findings:
        by_factor.setdefault(f.factor, []).append(f)
    for factor, title in FACTORS.items():
        items = by_factor.get(factor, [])
        out.append("## %s. %s" % (factor, title))
        if not items:
            out.append("- No automated findings.")
        for f in sorted(items, key=lambda f: (-SEVERITY[f.severity], f.file, f.line)):
            where = f.file if f.line == 0 else "%s:%d" % (f.file, f.line)
            out.append("- **%s** `%s` %s: %s. Fix: %s" % (f.severity, f.rule, where, f.message, f.fix))
        if factor in MANUAL:
            out.append("- Manual: %s" % MANUAL[factor])
        out.append("")
    v = sum(1 for f in findings if f.severity == "violation")
    c = len(findings) - v
    out.append("Total: %d violation(s), %d check(s)." % (v, c))
    if fixed:
        out.append("%d baseline finding(s) are fixed. Re-run with --write-baseline to lock in the progress." % fixed)
    return "\n".join(out)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Audit a repository for likely Twelve-Factor App violations.")
    parser.add_argument("--root", default=".", help="repository root (default: .)")
    parser.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                        help="glob relative to --root to skip; repeatable")
    parser.add_argument("--no-default-skip", action="store_true",
                        help="also scan directories skipped by default (build, bin, vendor, dist, target, ...)")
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

    files = list(walk(root, args.exclude, not args.no_default_skip))
    findings = scan_rules(root, files) + project_findings(root, files)

    if args.write_baseline:
        keys = sorted({f.fingerprint for f in findings})
        with open(args.write_baseline, "w", encoding="utf-8") as handle:
            json.dump({"version": 1, "fingerprints": keys}, handle, indent=2)
            handle.write("\n")
        print("Wrote %d known finding(s) to %s. Pass --baseline %s to report only new ones."
              % (len(keys), args.write_baseline, args.write_baseline))
        return 0

    fixed = 0
    if args.baseline:
        try:
            with open(args.baseline, encoding="utf-8") as handle:
                known = set(json.load(handle)["fingerprints"])
        except (OSError, ValueError, KeyError, TypeError) as err:
            parser.error("--baseline %s is not a file written by --write-baseline (%s)" % (args.baseline, err))
        current = {f.fingerprint for f in findings}
        fixed = len(known - current)
        findings = [f for f in findings if f.fingerprint not in known]

    if args.json:
        print(json.dumps({"scanned": len(files), "findings": [f._asdict() for f in findings],
                          "fixed_since_baseline": fixed, "manual": MANUAL}, indent=2))
    else:
        print(report_text(findings, fixed, len(files)))

    if args.fail_on:
        threshold = SEVERITY[args.fail_on]
        if any(SEVERITY[f.severity] >= threshold for f in findings):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
