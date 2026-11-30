# Migrating an existing app toward twelve-factor

The factors describe an end state. A legacy app reaches it factor by factor, with each change deployed and verified before the next. The one hard rule while migrating: no change may add a new violation (a ratchet).

The order and techniques below are this skill's advice. The twelve-factor text describes the target, not how to migrate to it.

## 1. Map what exists

Before changing anything, write down:

- how the app is built, released and started today, step by step, including manual steps;
- every deploy (production, staging, test boxes, laptops) and how its config differs;
- every backing service and how the app finds it;
- where logs, sessions, uploads and caches live;
- how admin tasks and migrations run, and from which code.

Then run the audit and record the result as a baseline:

```bash
python3 <skill-dir>/scripts/audit_12factor.py --root . --write-baseline 12factor-baseline.json
```

Then run it with `--baseline 12factor-baseline.json --fail-on violation` wherever checks already run (CI, a pre-commit hook, a scheduled job, or by hand before each release), so existing findings are tolerated while new ones fail. Re-run `--write-baseline` whenever findings get fixed.

## 2. Add a safety net

Behaviour must not change while the deployment model changes. Add smoke tests at the outermost layer (HTTP checks of key pages and APIs, a worker processing one job) that run against every new release before traffic reaches it. Make rollback to the previous release a single, practised step.

No staging, no automated tests, one production box? Then take a backup before each change, deploy in a quiet window, and verify with a written manual checklist of the same key paths. Turn the checklist into automated smoke tests as soon as you can.

## 3. Work in this order

Cheap, low-risk, high-value factors come first. Invasive ones come last.

| Step | Factor | Why this position |
|---|---|---|
| 1 | III Config: secrets out of code | Biggest security risk, small mechanical change. Rotate every exposed secret. |
| 2 | XI Logs to stdout | One handler change; unlocks platform log collection for everything after. |
| 3 | II Dependencies: manifest and lockfile | Makes builds reproducible, which the next steps rely on. |
| 4 | IV Backing services via URLs in config | Mostly mechanical once config is externalized. |
| 5 | V Build, release, run: one artifact | One versioned artifact per commit (package, jar, tarball, installer, VM image or container image). Enables safe rollback. |
| 6 | IX Disposability: SIGTERM, faster startup | Needed before the platform moves processes around. |
| 7 | VII Port binding | Easy for most stacks; harder for apps that live inside an app server (see below). |
| 8 | XII Admin processes from the same release | Move migrations and scripts into the codebase. |
| 9 | VI Processes: remove in-process state | Sessions, uploads, local caches. Touches behaviour, so test carefully. |
| 10 | VIII Concurrency: split process types | Pull background work out of web processes. |
| 11 | X Dev/prod parity | Ongoing: same services locally, faster deploys. |
| 12 | I Codebase: split or merge repos | Often an organizational change. Do it when the rest is stable. |

Reorder when one factor blocks a goal. For example, autoscaling needs VI and IX before anything else.

## 4. Techniques per factor

**Config (III)**
- Introduce one config module that reads env vars and falls back to the current values. Callers switch to the module first. The fallbacks are deleted last, as values are set in each deploy.
- Collapse `production.yml` and `staging.yml` into a single file template where every varying value is a variable, then remove the file.
- Replace `if env == "production"` with the specific flag it really means.
- Move secrets out of the repo, into the platform's secret store, or on plain servers into a root-owned file or the service manager's environment (a systemd `EnvironmentFile`, Windows service settings) outside the deploy directory. Then rotate them. Purge them from history only if policy requires it; rotation is what actually protects you.

**Logs (XI)**
- Add a stdout handler beside the existing file handler, confirm the platform collects it, then remove the file handler.
- Switch to structured output once lines reach stdout.

**Dependencies (II)**
- Generate a lockfile from what production actually runs (`pip freeze`, the versions installed on the server) before upgrading anything.
- Find shelled-out tools with the audit (`II-shell-out`) and install them in the build image.

**Backing services (IV)**
- Wrap each client construction in a function that reads a URL from config. Fix one service at a time.

**Build, release, run (V)**
- Package what the current deploy produces into one versioned artifact first (a tarball, jar, package, installer or container image built with the current start command); optimize later.
- Name each artifact after its commit and promote the same artifact through every environment.
- Move `install`, asset compilation and migrations out of the start command.

**Disposability (IX)**
- Add the framework's graceful-shutdown hook and set the platform's grace period.
- Make the most important jobs idempotent before allowing workers to be killed at will.

**Port binding (VII), apps inside an app server**
- Java WAR in Tomcat or WebSphere: move to an embedded server (Spring Boot, Jetty, Undertow), or as an interim step build an image that contains Tomcat plus the WAR, so the artifact binds the port.
- PHP in Apache: an image with php-fpm and nginx or Apache inside it meets the contract, because the artifact is self-contained.
- IIS / .NET Framework: move to Kestrel when you go to .NET (Core); until then, a Windows container with IIS and the app is the interim.

**Processes (VI)**
- Sessions: add a shared session store and dual-write, then switch reads, then remove affinity.
- Uploads: write new files to object storage, backfill old ones, then remove local reads.
- In-memory caches: confirm every miss falls back to the source of truth, then move to a shared cache only if hit rates matter.

**Concurrency (VIII)**
- Move background threads or in-request async work onto a queue with a separate worker process type, one job type at a time.
- Remove daemonizing flags and PID files once a process manager or platform runs the processes.

**Admin processes (XII)**
- Move migration SQL and scripts into the repo as commands; run them from the deployed artifact as one-off jobs.

**Codebase (I)**
- Shared copied code becomes a versioned library. Environment branches merge into one main line, with differences moved to config.

## 5. When to stop

Some legacy systems never need every factor: a single-instance internal tool may never need VIII. Record each factor as meets, partly, does not, or not applicable, with the reason, so a gap reads as a decision rather than as neglect.
