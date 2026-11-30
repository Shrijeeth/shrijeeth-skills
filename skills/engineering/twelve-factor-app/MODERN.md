# Twelve-factor on modern platforms

12factor.net was last updated in 2017 and its examples are Heroku-era. The principles carry over to plain servers, containers, Kubernetes and serverless. Some practice has moved on, and the revision effort is discussing how to reflect that.

## Factor to platform mapping

This mapping is this skill's guidance, not text from the source.

| Factor | VMs / on-prem servers (systemd, Windows services) | Containers / Kubernetes | Serverless (functions) | PaaS |
|---|---|---|---|---|
| I Codebase | One repo per deployable; deploy a tagged commit | One repo per deployable, one image per commit | One repo per function group, one package per commit | One app per repo |
| II Dependencies | Lockfile plus pinned runtime (version file, OS package or VM image); tools installed by provisioning (Ansible, Chef, Puppet) | Lockfile plus pinned base image; system tools installed in the image | Lockfile; layers or bundled binaries | Buildpack reads the manifest |
| III Config | Service-manager environment (systemd `EnvironmentFile`, Windows service settings) or a root-owned file outside the deploy directory | Env vars from ConfigMaps and Secrets, or mounted secret files | Function env vars plus a secrets manager | Config vars |
| IV Backing services | URLs in that environment; DNS names rather than IPs | URLs in config; managed services attached per environment | Same, with IAM-scoped access | Add-ons attached through config vars |
| V Build, release, run | CI or a build box produces a versioned artifact (package, jar, tarball); release directories plus a `current` symlink (the original's Capistrano example) | CI builds the image once; release = image digest plus manifests and config (Helm or Kustomize, GitOps commit) | Versioned function plus alias; config attached per stage | Slug plus config = numbered release |
| VI Processes | Sessions and uploads in shared stores, not on one box's disk; no load-balancer affinity | No local state; avoid PersistentVolumes for app state; no `sessionAffinity` | Already stateless per invocation; never rely on warm-instance memory | Ephemeral filesystem |
| VII Port binding | The service binds a configured port behind the load balancer or reverse proxy | `containerPort` behind a Service or Ingress | Platform handles it; the app is a handler | `PORT` provided by the platform |
| VIII Concurrency | One service unit per process type, several instances per host or across hosts | One Deployment per process type; Horizontal Pod Autoscaler | Concurrency managed by the platform | Process types, scaled with the CLI |
| IX Disposability | systemd `TimeoutStopSec` / Windows service stop timeout; drain from the load balancer before stopping | Handle SIGTERM within `terminationGracePeriodSeconds`; readiness probes; `preStop` hook to drain | Cold-start time; idempotent handlers for retries | SIGTERM, then SIGKILL after a grace period |
| X Dev/prod parity | Same OS and service versions locally (packages pinned to production's, or a VM image) | Same images locally (Compose, kind, Tilt, dev containers); Testcontainers in tests | Local emulators are approximations; test against real cloud services in a dev account | Same add-on plans in staging |
| XI Logs | stdout captured by journald or the service wrapper, shipped by an agent (rsyslog, Fluent Bit, Vector) | stdout and stderr collected by a node agent (Fluent Bit, Vector, OpenTelemetry Collector) | stdout to the platform's log service | Log drains |
| XII Admin processes | Run the command from the current release directory with the service's environment loaded | A Job, or `kubectl run`, using the same image tag and config | A one-off invocation of a dedicated function from the same package | `heroku run` or an equivalent one-off dyno |

## Where practice has moved on

These are the main tensions with the 2017 text. Each is tied to an open proposal in the revision repo (`github.com/twelve-factor/twelve-factor`). None was accepted as of November 2026.

**Secrets as mounted files (Config).** Issue #4 notes that Kubernetes and secret stores such as the Vault and AWS CSI drivers often mount secrets as files, and that Kubernetes itself does this for service-account tokens. It proposes allowing several ways to pass values in. Practical reading: the principle is config supplied by the platform per deploy and kept out of the code, whether it arrives as env vars or as mounted files. Prefer files for secrets when the platform supports rotation. Env vars can leak into crash dumps and child processes.

**Logs toward telemetry (Logs).** Issue #3, referencing a Honeycomb article on twelve-factor and modern observability, argues that the spirit still holds but `stdout` is too specific. Apps should send standards-based telemetry (OpenTelemetry logs, traces and metrics) to a destination configured by the platform. Practical reading: emitting OTLP to a collector address taken from config keeps the factor's intent, because the app does not choose where the data ends up.

**Identity (proposed new factor).** Issue #9 and PR #34 propose a factor for workload identity: short-lived credentials provided by the platform, only at runtime, refreshed automatically, and scoped per backing service to avoid the confused-deputy problem. Examples under discussion are SPIFFE x509/JWT SVIDs and OIDC tokens. Practical reading: prefer cloud workload identity (IRSA, GKE Workload Identity, Azure Managed Identity) over long-lived keys in config.

**Admin processes merged into Processes.** PR #32 proposes folding factor XII into VI, keeping its rules.

**Factors grouped into facets.** PR #40 proposes grouping factors by the benefit they deliver together.

## Later extensions by others

The revision repo's README links these as prior art. They are not part of twelve-factor.

- Kevin Hoffman, _Beyond the Twelve-Factor App_ (O'Reilly, 2016), revises the list to fifteen, adding **API first**, **telemetry**, and **authentication and authorization**.
- NGINX's twelve-factor amendments (since removed from their site), the CNCF post "Twelve-Factor App anno 2022", and IBM's "7 missing factors from 12-factor applications" cover similar ground.

Treat these as useful additions when a service needs them, and say where each recommendation comes from.
