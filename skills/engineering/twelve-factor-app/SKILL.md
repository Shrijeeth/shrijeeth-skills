---
name: twelve-factor-app
description: Design, audit, or migrate a service with the Twelve-Factor App methodology (12factor.net). Use when the user mentions twelve-factor or 12-factor, cloud-native readiness, moving an app to containers, Kubernetes, a PaaS or serverless, storing config or secrets in the environment, hard-coded credentials, environment-specific config files, logging to files vs stdout, stateless processes or sticky sessions, graceful shutdown, build/release/run separation, dev/prod parity, or running migrations and one-off admin tasks.
---

# The Twelve-Factor App

Twelve-Factor is a methodology for building software that runs as a service. It was written by Adam Wiggins, drawing on Heroku's experience of running a very large number of apps. Its core is a **contract between the app and the platform it runs on**: the app declares what it needs and behaves predictably, so any compliant platform can build, configure, run, scale, and replace it. The revision effort's VISION.md calls that contract "the essence".

The factors apply in any language and with any backing services. They are about the app's relationship with its environment, not about its internal structure. For internal structure, call the Skill tool with "hexagonal-architecture".

## Sources and status

- **The original** is at 12factor.net, written by Adam Wiggins, page footer "Last updated 2017".
- **The revision:** in late 2024 the text was open-sourced at `github.com/twelve-factor/twelve-factor` (the repository was created in October 2024). A maintainer group is revising it on the `next` branch, which "will ultimately replace" 12factor.net.
  - By March 2025, every factor had been rewritten into numbered principle statements, each with Examples and Guidance. The rules themselves stayed the same.
  - Open proposals, not yet accepted:
    - a new **Identity** factor;
    - merging **Admin processes** into **Processes**;
    - allowing **mounted secrets** next to env vars;
    - generalizing **Logs** toward standards-based **telemetry** (OpenTelemetry).
  - See [MODERN.md](MODERN.md).

When this skill says "the factor says", it means 12factor.net or the merged revision text. Platform mappings and the migration order are this skill's own advice, and are marked as such.

## The twelve factors

The factors describe a target state. An existing app moves toward them one factor at a time ([LEGACY.md](LEGACY.md)), and an app that meets some of them is partly compliant, not failing.

| # | Factor | Rule (original one-liner) | The quick check |
|---|---|---|---|
| I | Codebase | One codebase tracked in revision control, many deploys | One repo per app; every deploy (prod, staging, laptops) runs a commit from it. |
| II | Dependencies | Explicitly declare and isolate dependencies | A manifest and lockfile list everything. No reliance on system-wide packages or tools. |
| III | Config | Store config in the environment | Everything that varies per deploy comes from outside the code. Could you open-source the repo right now without leaking a credential? |
| IV | Backing services | Treat backing services as attached resources | The database, queue, cache, SMTP and third-party APIs are all attached through config. Swapping one needs no code change. |
| V | Build, release, run | Strictly separate build and run stages | Build once into an artifact. Release = artifact + config, immutable and uniquely identified. Run starts it with no extra steps. |
| VI | Processes | Execute the app as one or more stateless processes | No request depends on memory or disk from an earlier one. No sticky sessions. |
| VII | Port binding | Export services via port binding | The app itself listens on a port given by config. It is not deployed into a separately running server. |
| VIII | Concurrency | Scale out via the process model | Separate process types (web, worker, scheduler) scale independently. No daemonizing or PID files. |
| IX | Disposability | Maximize robustness with fast startup and graceful shutdown | Starts in seconds. On SIGTERM it finishes or hands back in-flight work, and survives being killed outright. |
| X | Dev/prod parity | Keep development, staging, and production as similar as possible | Same kinds and versions of backing services everywhere. Small time, personnel and tools gaps. |
| XI | Logs | Treat logs as event streams | Write an unbuffered event stream to stdout. Never route or store logs from inside the app. |
| XII | Admin processes | Run admin/management tasks as one-off processes | Migrations and fix-up scripts ship with the app and run against the same release and config. |

Full detail per factor, with what to look for in code and how to fix it, is in [FACTORS.md](FACTORS.md).

## When it fits, and when it does not

It fits anything that runs as a long-lived or request-driven service on infrastructure someone may rebuild, scale, or replace: web apps, APIs, workers, schedulers, and stream consumers.

Apply it selectively, and say so, for:
- **Desktop and mobile clients, CLIs, embedded firmware.** Codebase, Dependencies and Config still apply. Port binding, Concurrency and Logs mostly do not.
- **Stateful infrastructure itself** (databases, brokers, storage). These *are* the backing services; Processes does not apply to them.
- **Serverless functions.** The platform owns port binding, concurrency and most of disposability. Config, Logs, statelessness and build/release/run still matter, and cold starts make startup time matter more.

Partial compliance is normal. Report it factor by factor rather than as pass or fail.

## Workflows

Pick the one that matches the request.

### A. Designing a new service

1. Choose the process types up front (web, worker, scheduler) and how each one starts.
2. List every value that varies per deploy, and every backing service, as named config (`DATABASE_URL`, `QUEUE_URL`, `PORT`). Read config once at startup, fail fast if a value is missing, and pass it inward.
3. Declare dependencies with a lockfile, and build one versioned artifact (a package, jar, tarball, VM image or container image) that every environment runs.
4. Log to stdout as structured events. Handle SIGTERM. Keep state in backing services only.
5. Ship migrations and admin tasks as commands in the same codebase, runnable against any release.
6. Run the same backing service types and versions locally (containers make this cheap).

### B. Auditing an existing service

1. Run the audit script (below) for the mechanical findings.
2. Walk the twelve factors in [FACTORS.md](FACTORS.md) for what a script cannot see: how deploys happen, who runs them, how admin tasks run, whether staging matches production.
3. Report a scorecard: one row per factor with **meets / partly / does not / not applicable**, the evidence (file:line or the process observed), and the smallest next fix. Order fixes by risk reduction per effort.

### C. Migrating a legacy app

Do not attempt all twelve at once. Follow [LEGACY.md](LEGACY.md): map the current deploy pipeline, add a safety net, then fix factors in a deliberate order. Start with secrets out of code and logs to stdout, which are cheap and lower risk. Leave splitting codebases and removing in-process state for later, because they are invasive. Ratchet with the audit script's baseline so no new violations land while old ones get fixed.

### D. Mapping to a platform

For containers, Kubernetes, PaaS, or serverless, [MODERN.md](MODERN.md) maps each factor to the platform feature that satisfies it. It also covers where current practice has moved past the 2017 text: mounted secrets, OpenTelemetry, and workload identity.

## Audit script

`scripts/audit_12factor.py` (in this skill's directory, Python 3.8+, standard library only) scans a repository and reports likely violations grouped by factor. Every finding is either a **violation** (very likely wrong, such as a committed private key) or a **check** (a heuristic hint to confirm by reading the code). Matched secret values are never printed.

```bash
python3 <skill-dir>/scripts/audit_12factor.py --root .
python3 <skill-dir>/scripts/audit_12factor.py --root . --json
python3 <skill-dir>/scripts/audit_12factor.py --root . --write-baseline 12factor-baseline.json   # once, in an existing codebase
python3 <skill-dir>/scripts/audit_12factor.py --root . --baseline 12factor-baseline.json --fail-on violation   # gate: new findings only
```

- `--exclude GLOB` (repeatable) skips paths. Test files are skipped automatically for rules where test fixtures are expected, such as `localhost` URLs.
- `--write-baseline FILE` records today's findings; `--baseline FILE` then reports only new ones. Use these to adopt it in an existing codebase, wherever checks run (CI, a pre-commit hook, or by hand before a release).
- `--fail-on violation|check` sets which findings make the exit code `1`. Without it, the script only reports and exits `0`.

- The tracked-file rules (a committed `.env`, version control present) need git. Without git, or with another version control system, those rules are skipped or reported only as a check.
- Directories that usually hold dependencies or build output (`node_modules`, `vendor`, `build`, `dist`, `bin`, `target`, `obj`, …) are skipped. Pass `--no-default-skip` if a legacy app keeps source in one of them.
- Without Python, walk the factor table and the questions in [FACTORS.md](FACTORS.md) by hand; the script only speeds that up.

The script finds symptoms in files. It cannot see the deploy pipeline, the runtime platform, or team process, so factors I, V, X and XII need the manual questions in [FACTORS.md](FACTORS.md).

## Reference files

- [FACTORS.md](FACTORS.md): each factor's principles (original and revised text), what violations look like in code, how to fix them, and questions to ask.
- [LEGACY.md](LEGACY.md): migrating an existing app: order of work, techniques per factor, ratcheting.
- [MODERN.md](MODERN.md): factor-to-platform mapping (containers, Kubernetes, PaaS, serverless), open revision proposals, and later extensions such as API first, telemetry, and security.
- [REFERENCES.md](REFERENCES.md): sources.
