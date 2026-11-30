# The factors in detail

For each factor:

- **Principles:** the statements from the revised text (github.com/twelve-factor/twelve-factor, `next` branch), which keep the 12factor.net rules and restate them as numbered principles.
- **Looks like:** the violations you can spot in code or process.
- **Fix:** how to resolve them.
- **Ask:** questions to answer by hand, because a script cannot see the answer.
- **Audit:** the `audit_12factor.py` rule IDs that cover the factor.

The "Looks like" and "Fix" lists are this skill's practical guidance. They build on the source's examples but are not quoted from it.

## I. Codebase: one codebase tracked in revision control, many deploys

**Principles**
1. The app is always tracked in version control. A codebase is one repo, or a set of repos sharing a root commit.
2. Codebase and app are one-to-one. Several codebases means a distributed system, and each component is its own app. Several apps sharing code is a violation: shared code belongs in libraries pulled in through the dependency manager.
3. One codebase has many deploys (production, staging, every developer's copy), possibly at different commits.

**Looks like:** code copied between repos; a "deploy branch" per environment carrying divergent code; hotfixes edited directly on servers; one app's code spread over several repos that must be released together.

**Fix:** extract shared code into versioned libraries; deploy every environment from the same history (a tag or commit, not a long-lived environment branch); make each separately deployed component its own app.

**Monorepos.** A strict reading of principle 2 questions putting several apps in one repo. Common practice, and this skill's interpretation: a monorepo is acceptable when each app has its own build and deploy, and shared code goes through declared internal packages rather than direct file reaches.

**Ask:** Can every running instance be traced to a commit? Is any code deployed that is not in version control?

**Audit:** `I-no-vcs`.

## II. Dependencies: explicitly declare and isolate dependencies

**Principles**
1. The app is built and run in deterministic environments.
2. It never relies on system-wide packages being implicitly present: it declares every dependency in a manifest and isolates them at runtime. It uses both declaration and isolation, the same way in dev and prod.
3. It never relies on system tools being implicitly present. If it must shell out to a tool (the original names ImageMagick and `curl`), that tool is vendored into the app.

**Looks like:** no manifest, or a manifest without a lockfile; "install these first" steps in a README; code that shells out to `convert`, `ffmpeg`, `curl` or `git`, expecting them on the host; globally installed language packages.

**Fix:** add the ecosystem's manifest and lockfile (`package-lock.json`, `poetry.lock`/`uv.lock`, `go.sum`, `Gemfile.lock`, `Cargo.lock`, Gradle or Maven lockfiles). Put system tools into the build artifact (bundled binaries, a package dependency, or the container image) or replace them with libraries. Pin the toolchain and runtime versions (a version file such as `.tool-versions` or `.nvmrc`, a pinned VM or base image).

**Ask:** Can a new machine with only the language runtime (or only a container runtime) build and run the app from the repo?

**Audit:** `II-no-manifest`, `II-no-lockfile`, `II-shell-out`.

## III. Config: store config in the environment

**Principles**
1. Config is strictly separated from code. Config is everything that varies between deploys: backing-service handles, credentials, per-deploy values such as the canonical hostname. Internal wiring that does not vary (routes, how modules are connected) is not config, and stays in code.
2. Config is stored in environment variables: easy to change per deploy, hard to commit by accident, and language-neutral.
3. Env vars are granular controls, managed independently per deploy, and never grouped into named "environments". Grouping explodes combinatorially: `development`, `test`, `production`, then `staging`, `qa`, then `joes-staging`.

The litmus test, quoted from the source: "whether the codebase could be made open source at any moment, without compromising any credentials."

**Looks like:** credentials or connection strings in source; committed `.env` files; `config/production.yml`, `settings_prod.py`, `application-prod.yml`; `if ENV == "production"` branches that change behaviour; config read lazily all over the codebase.

**Fix:** move every per-deploy value into a named variable. Read and validate them in one place at startup, and fail fast on missing values. Replace environment branches with specific flags (`FEATURE_X_ENABLED`, `EMAIL_DELIVERY=smtp`). Keep a committed `.env.example` with placeholder values. Rotate any secret that was ever committed: removing it from the repo is not enough.

**Note:** an open proposal would also allow secrets mounted as files (Kubernetes Secrets, the Vault CSI driver), and many platforms already prefer this. The principle (config outside the code, provided by the platform per deploy) matters more than the transport. See [MODERN.md](MODERN.md).

**Ask:** Who can read production config, and where is it managed? How is a secret rotated?

**Audit:** `III-private-key`, `III-aws-key`, `III-secret-literal`, `III-credential-url`, `III-env-file-committed`, `III-env-named-config`, `III-env-branching`.

## IV. Backing services: treat backing services as attached resources

**Principles**
1. The app relies on backing services for normal operation: anything it uses over the network, such as datastores, queues, SMTP, caches, and third-party APIs.
2. Each distinct backing service is an attachable resource. The code does not distinguish local services from third-party ones. Resources can be attached and detached without code changes, for example swapping a failing database for one restored from backup, or local MySQL for Amazon RDS.
3. Every service is referenced through a connection string (resource handle) stored in config.

**Looks like:** hosts or ports written into code (`localhost:5432`, `redis://127.0.0.1`); code branches on whether a service is "local" or "managed"; a service discovered by a hard-coded name instead of config.

**Fix:** one URL-style variable per resource (`DATABASE_URL`, `REDIS_URL`, `SMTP_URL`). Two databases are two resources with two handles. Put the client construction behind one factory that reads the handle.

**Ask:** Could you point the app at a restored copy of its database just by changing config and restarting?

**Audit:** `IV-hardcoded-host`.

## V. Build, release, run: strictly separate build and run stages

**Principles**
1. There are distinct stages. **Build** turns code into an executable bundle, fetching dependencies and compiling assets. **Release** combines a build with a deploy's config. **Run** launches processes from a release.
2. Each release is a unique, immutable snapshot with an ID (a timestamp or an incrementing `v100`). Releases form an append-only ledger: any change creates a new release, and you roll back by selecting an older one. Code cannot be changed at runtime.
3. Push complexity into build and keep run minimal. Run restarts unattended (at night, after a crash), while build fails in front of a developer.

**Looks like:** `git pull` on servers; `npm install` or `pip install` in the start command; patching files in a running container; migrations or asset compilation at process start; images rebuilt per environment.

**Fix:** build one artifact per commit (an image with a digest, a jar, a tarball), promote the same artifact through environments, and attach config at release. Move installs and asset compilation into the build. Keep releases so rollback is a pointer change.

**Ask:** Is the artifact in production byte-identical to the one tested in staging? How long does a rollback take, and does it rebuild anything?

**Audit:** `V-install-at-start`, `V-git-pull-deploy`.

## VI. Processes: execute the app as one or more stateless processes

**Principles**
1. The app runs as one or more processes.
2. Processes are stateless and share nothing. Persistent data lives in a stateful backing service. Memory and local disk serve only as a brief, single-transaction cache, never assumed to be there for a later request or job, because restarts and other processes make that false. Sticky sessions "should never be used or relied upon". Session data belongs in a time-expiring store such as Memcached or Redis. Compile assets during build, not into the filesystem at runtime.

**Looks like:** in-memory or file-based session stores; uploads written to local disk and served later; in-process caches that hold the source of truth; load-balancer session affinity; cron state kept in memory.

**Fix:** sessions go in Redis, Memcached or the database (or stateless signed tokens); uploads go to object storage; caches go to a shared cache, with a cache miss always tolerated; any affinity is removed once the state lives outside the process.

**Ask:** If you kill a random process right now, does any user lose data or get logged out?

**Audit:** `VI-sticky-session`, `VI-local-session-store`.

## VII. Port binding: export services via port binding

**Principles**
1. The app is completely self-contained. It does not rely on a webserver being injected at runtime (a module inside Apache, a WAR inside Tomcat). It embeds a server library through its dependencies and exports HTTP by binding to a port. A routing layer maps public hostnames to that port.
2. Any protocol can be exported this way, and one app can be another app's backing service through a URL in config.

**Looks like:** the port written into the code; a WAR/EAR deployed into a shared app server; apps that only run under a specific system Apache or IIS setup.

**Fix:** read the port from config (`PORT`); embed the server (Jetty, Undertow or Netty via Spring Boot, Kestrel, Gunicorn or Uvicorn, Puma, Node's HTTP server). For PHP, ship php-fpm and the web server inside the app's artifact so the artifact itself binds the port.

**Ask:** Can you run the artifact on a clean host with one command and reach it on the configured port?

**Audit:** `VII-hardcoded-port`, `VII-war-packaging`.

## VIII. Concurrency: scale out via the process model

**Principles**
1. Every running program is one or more processes.
2. Processes are first-class citizens, modelled on the Unix process model.
3. The app scales out by giving each kind of work a **process type** (web, worker…), and running as many processes of each as needed. The set of types and counts is the **process formation**. Threads and async inside a process are fine, but one machine only grows so far.
4. The execution environment manages processes. Apps never daemonize or write PID files. systemd, a cloud process manager, or Foreman in development handles output, crashes, restarts and shutdowns.

**Looks like:** background jobs run in threads inside the web process with no way to scale them separately; `nohup … &`, `--daemon`, PID files; a home-grown supervisor inside the app.

**Fix:** declare process types (a Procfile, separate Kubernetes Deployments, separate services); run in the foreground; let the platform restart and scale.

**Ask:** Can you scale background work without scaling web, and the other way round?

**Audit:** `VIII-daemonize`.

## IX. Disposability: maximize robustness with fast startup and graceful shutdown

**Principles**
1. Processes are disposable: they can start or stop at a moment's notice.
2. They minimize startup time, ideally to a few seconds, so the platform can move and scale them quickly.
3. They shut down gracefully on SIGTERM. A web process stops listening, finishes in-flight requests, and exits. A worker returns its current job to the queue (a RabbitMQ NACK, for example). Jobs should be reentrant, or wrapped in transactions, or idempotent.
4. They are robust against sudden death. Work in progress is recoverable or retried without manual intervention (the original points to crash-only design).

**Looks like:** no signal handling; minutes-long warm-up (cache preloading, migrations at boot); jobs that corrupt data if interrupted; long requests that cannot be retried.

**Fix:** handle SIGTERM (or use the framework's graceful-shutdown hook); set the platform's grace period above the longest normal request or job; make jobs idempotent (idempotency keys, upserts, outbox); move warm-up work off the startup path or make it lazy.

**Ask:** What happens to a job when its worker is killed with SIGKILL halfway through?

**Audit:** `IX-no-signal-handling`.

## X. Dev/prod parity: keep development, staging, and production as similar as possible

**Principles**
1. Minimize three gaps. **Time:** code reaches production in hours, not weeks. **Personnel:** the people who write the code deploy it and watch it. **Tools:** the stack in development matches production.
2. Use the same **type and version** of each backing service in every deploy. Adapters (ORMs, queue libraries) are useful, but they do not justify SQLite locally and PostgreSQL in production. Small incompatibilities break code in production.

**Looks like:** SQLite or in-memory substitutes in development; different major versions between staging and production; weekly or monthly deploys; a separate ops team deploying code it did not write.

**Fix:** run the same backing services locally at production versions, by whatever means the team has (OS packages pinned to the production version, a shared dev instance, or containers such as Docker Compose, Testcontainers and dev containers); deploy small and often; give developers deploy access and production visibility.

**Ask:** How long does a merged change take to reach production? What differs between staging and production?

**Audit:** `X-sqlite-with-server-db`.

## XI. Logs: treat logs as event streams

**Principles**
1. Logs are the stream of time-ordered events aggregated from all running processes and backing services.
2. The app never concerns itself with routing or storing its output stream. It does not write or manage log files. Each process writes unbuffered to stdout. The execution environment captures, collates and routes the streams to destinations the app neither sees nor configures (log routers such as Logplex and Fluentd; destinations such as indexing systems, Splunk, or Hadoop/Hive).

**Looks like:** file handlers and appenders, log rotation configured inside the app, the app shipping logs to a vendor endpoint, log paths in config.

**Fix:** a stdout handler with structured output (JSON lines with timestamp, level, and request or trace IDs); routing and retention move to the platform's agent or collector.

**Note:** an open proposal would generalize this toward standards-based telemetry such as OpenTelemetry, keeping the spirit (the app emits, the platform routes). See [MODERN.md](MODERN.md).

**Ask:** Where do logs go today, and who can change that without a code deploy?

**Audit:** `XI-log-file`.

## XII. Admin processes: run admin/management tasks as one-off processes

**Principles**
1. Regular business processes and one-off admin tasks are distinct: migrations, consoles and REPLs, one-time scripts.
2. Admin tasks run in an environment identical to the long-running processes: the same release, codebase, config and dependency isolation. Admin code ships with application code to avoid synchronization problems. In production, run them through the platform's one-off execution (ssh or a remote command); locally, run them from the checkout.

**Looks like:** migration scripts kept in a separate repo; fix-up SQL pasted by hand; a "jump box" with its own copy of the code; scripts that need different dependencies from the app.

**Fix:** migrations and tasks become commands inside the app (`manage.py`, `rake`, `bin/console`, a CLI entry point); run them as a one-off process from the same artifact and config: on a server, from the deployed release directory with the service's environment loaded; on a platform, its one-off command (a Kubernetes Job with the same image tag, `heroku run`, an ECS task).

**Note:** an open proposal would merge this factor into Processes. See [MODERN.md](MODERN.md).

**Ask:** Which release did the last migration run from? Could someone run a script against production from code that is not deployed?

**Audit:** none; this factor is about process, so check it by hand.
