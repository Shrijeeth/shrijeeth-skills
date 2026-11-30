---
name: twelve-factor-app
description: Design, audit, or migrate a service against the Twelve-Factor App methodology. Use when the user asks about twelve-factor or 12-factor, cloud-native or deployment readiness, config or secrets in code, environment-specific config files, logging to files, stateless processes, graceful shutdown, build/release/run, dev/prod parity, or how to run migrations and one-off tasks.
---

# The Twelve-Factor App

A contract between an app and the platform that runs it: the app declares what it needs and behaves predictably, so the platform can build, configure, run, scale and replace it. The factors describe a target state. Report compliance factor by factor (meets, partly, does not, not applicable), never as pass or fail, and move existing apps toward it one factor at a time ([LEGACY.md](LEGACY.md)).

History, plain-language explanations and sources for humans: [docs/engineering/twelve-factor-app](https://github.com/Shrijeeth/shrijeeth-skills/tree/main/docs/engineering/twelve-factor-app).

## The checklist

| # | Factor | Check |
|---|---|---|
| I | Codebase | One repo per app; every deploy runs a commit from it. |
| II | Dependencies | Manifest plus lockfile; no system-wide packages or tools assumed (vendor them into the artifact). |
| III | Config | Everything that varies per deploy comes from outside the code; no per-environment config files or `if env == "production"` branches. Could the repo be published without leaking a credential? |
| IV | Backing services | Each one attached by a URL in config; swapping one needs no code change. |
| V | Build, release, run | One versioned artifact per commit; release = artifact + config, immutable; no installs or migrations in the start command. |
| VI | Processes | No state kept between requests in memory or on local disk; no sticky sessions. |
| VII | Port binding | The app embeds its server and binds a configured port. |
| VIII | Concurrency | Separate process types that scale independently; no daemonizing or PID files. |
| IX | Disposability | Fast start; SIGTERM finishes or returns in-flight work; jobs survive being killed. |
| X | Dev/prod parity | Same type and version of every backing service in all deploys; small time and people gaps. |
| XI | Logs | Unbuffered events to stdout; the app never routes or stores logs. |
| XII | Admin processes | Migrations and scripts ship in the codebase and run from the deployed release with its config. |

Mistakes agents often make, so check for them:
- **Leaked secrets:** removing a committed secret without saying it must be **rotated**.
- **Container assumptions:** assuming containers or Kubernetes. A VM with systemd can meet every factor ([MODERN.md](MODERN.md) has a VM column).
- **Environment groups:** proposing per-environment config files, which factor III forbids, instead of granular variables.
- **Scope:** applying the factors wholesale to CLIs, desktop apps or databases. Only some of them apply there.

## Workflows

**A. New service.**
1. Choose the process types.
2. Name every per-deploy value and backing service as config, read once at startup, and fail fast if any is missing.
3. Build one artifact with a lockfile.
4. Log structured events to stdout, and handle SIGTERM.
5. Ship admin tasks as commands in the codebase.
6. Run the same service versions locally.

**B. Audit.** Run the audit script, then walk [FACTORS.md](FACTORS.md) for what a script cannot see: how deploys happen, who runs them, how admin tasks run, and whether staging matches production. Report a scorecard row per factor with evidence and the smallest next fix, ordered by risk reduction per effort.

**C. Legacy migration.** Follow [LEGACY.md](LEGACY.md): map the deploy pipeline, add a safety net, then fix in order. Secrets out of code and logs to stdout come first; codebase splits and removing in-process state come last. Gate with the audit's baseline.

**D. Platform mapping.** Use [MODERN.md](MODERN.md) for VMs, containers/Kubernetes, serverless and PaaS, and for the open revision proposals (mounted secrets, telemetry, workload identity).

## Audit script

`scripts/audit_12factor.py` (Python 3.8+, standard library only) reports likely violations by factor, as violations or checks. It never prints secret values.

```bash
python3 <skill-dir>/scripts/audit_12factor.py --root .
python3 <skill-dir>/scripts/audit_12factor.py --root . --write-baseline 12factor-baseline.json   # once, existing code
python3 <skill-dir>/scripts/audit_12factor.py --root . --baseline 12factor-baseline.json --fail-on violation
```

- **Options:** `--exclude GLOB`, `--json`, and `--no-default-skip` (to scan `build/`, `vendor/` and the like).
- **Git:** the tracked-file rules need git, and are reported only as checks without it.
- **Limits:** it cannot see deploy pipelines or team process. Factors I, V, X and XII need the manual questions in FACTORS.md. Without Python, walk the checklist by hand.

## Reference files

- [FACTORS.md](FACTORS.md): each factor's principles, what violations look like, fixes, questions to ask, and the audit rule IDs.
- [LEGACY.md](LEGACY.md): migration order and techniques per factor.
- [MODERN.md](MODERN.md): the platform mapping table, open revision proposals, later extensions.
