# The Twelve-Factor App

A guide for people. The agent skill lives in [skills/engineering/twelve-factor-app](../../../skills/engineering/twelve-factor-app/SKILL.md), with its checklists and audit script. This page explains where the methodology comes from and what each factor means.

## What it is

Twelve-Factor is a methodology for building software that runs as a service. It was written by Adam Wiggins, a Heroku co-founder, from the experience of running a very large number of apps on Heroku. The site says it is aimed at "avoiding the cost of software erosion".

Its core is a **contract between an app and the platform it runs on**. The app declares what it needs and behaves predictably, so any compliant platform can build, configure, run, scale and replace it. The factors are about that relationship with the environment, not about the app's internal structure. For internal structure, see the [Hexagonal Architecture guide](../hexagonal-architecture/README.md).

## History and current status

- **The original** is at [12factor.net](https://12factor.net). It was first written around 2011, and its pages say "Last updated 2017". The examples are from the Heroku era: Capistrano, Foreman, Logplex.
- **The open-source revision:** in late 2024 the text was moved to [github.com/twelve-factor/twelve-factor](https://github.com/twelve-factor/twelve-factor). A maintainer group revises it on the `next` branch, which "will ultimately replace" 12factor.net. By March 2025 every factor had been restructured into numbered principles, each with examples and guidance. The rules themselves did not change.
- **Open proposals, not yet accepted:**
  - a new **Identity** factor (short-lived workload credentials);
  - allowing **mounted secret files** next to environment variables;
  - generalizing **Logs** toward standards-based **telemetry** such as OpenTelemetry;
  - merging **Admin processes** into **Processes**.

## The twelve factors in plain words

| # | Factor | What it means | Why it matters |
|---|---|---|---|
| I | Codebase | One repo per app, deployed many times. | Every running copy can be traced to a commit. |
| II | Dependencies | Declare every dependency in a manifest, isolate them, and rely on nothing installed system-wide. | A fresh machine can build and run the app. |
| III | Config | Everything that differs between deploys comes from the environment, not the code. | The code could be published without leaking a secret, and one build runs everywhere. |
| IV | Backing services | Databases, queues, caches and APIs are attached resources, located through config. | Swapping a database for a restored copy needs no code change. |
| V | Build, release, run | Build once, combine the build with config into an immutable release, then run it. | Rollback means picking an older release, and nothing is edited in production. |
| VI | Processes | Processes keep no state between requests; state lives in backing services. | Any process can be killed or added at any time. |
| VII | Port binding | The app contains its own web server and listens on a configured port. | The app is self-contained, and one app can be another's backing service. |
| VIII | Concurrency | Scale by running more processes of each type (web, worker). | Background work scales separately from web traffic. |
| IX | Disposability | Start fast, shut down gracefully on SIGTERM, survive sudden death. | Deploys, scaling and crashes do not lose work. |
| X | Dev/prod parity | Keep development, staging and production close in time, people and tools. | What works locally works in production. |
| XI | Logs | Write events to stdout; the platform routes and stores them. | Logging can change without a code change. |
| XII | Admin processes | Run migrations and one-off tasks from the same release and config as the app. | Admin code never drifts from the app it changes. |

## Common questions

**Do I need containers or Kubernetes?** No. The factors predate both. A systemd service on a VM can meet all twelve: config from the service's environment file, logs to journald, one versioned artifact per commit.

**Are monorepos forbidden?** The strict wording says one codebase per app. A monorepo works when each app has its own build and deploy, and shared code goes through declared packages.

**Must secrets be environment variables?** The original says so. An open proposal in the revision would also allow mounted secret files, which many platforms prefer. The principle that matters is that config comes from the platform per deploy and stays out of the code.

**Is it all or nothing?** No. Report compliance factor by factor. Existing apps move toward it one factor at a time.

## Further reading

- [REFERENCES.md](REFERENCES.md): the sources, including the revision repo and the open proposals.
