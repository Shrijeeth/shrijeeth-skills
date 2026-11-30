---
name: hexagonal-architecture
description: Design, refactor, or review code with Hexagonal Architecture (Ports and Adapters). Use when the user asks for hexagonal architecture or ports and adapters, wants business logic decoupled from the database, UI, framework or vendor SDKs so it can be tested without them, or asks where a port, adapter, or wiring code belongs.
---

# Hexagonal Architecture (Ports and Adapters)

Business rules live inside the app. Everything that talks to the world (UI, HTTP, queues, databases, email, other services, the clock) lives outside. The inside talks out only through **ports** it owns: driving ports it offers, driven ports it requires. **Adapters** translate between a technology and a port. A **configurator** (usually `main`) wires them together.

Background and vocabulary for humans: [docs/engineering/hexagonal-architecture](https://github.com/Shrijeeth/shrijeeth-skills/tree/main/docs/engineering/hexagonal-architecture).

## Rules, and the mistake each prevents

These describe the target state. In an existing system, move toward them one slice at a time and never make the boundary worse ([LEGACY.md](LEGACY.md)).

1. **The app imports nothing from adapters, frameworks, ORMs, SDKs or drivers.** Only the language, its standard library, and small libraries with no I/O. *Prevents:* an app that can only run with its database.
2. **Ports live inside the app, in the app's types.** *Prevents:* ports in `infrastructure/`, shaped like a vendor API.
3. **Ports are shaped and named by purpose, not technology.** `ForPlacingOrders` or `OrderRepository`, never `PostgresPort` or `StripeGateway`. Do not rename working purpose-shaped interfaces just to add "For". *Prevents:* ports that break when a vendor changes.
4. **Adapters only translate.** *Prevents:* business rules in controllers, SQL or SDK callbacks.
5. **No technology types in port signatures.** No ORM entities, request objects, SDK errors or connections. Map at the adapter.
6. **Adapters never call each other.** A controller calls the app, never a repository.
7. **Only the configurator chooses and constructs adapters.** The app never reads env vars to pick one.
8. **Every port gets an in-memory test adapter as well as the production one.** If you cannot write it, the port is shaped like its technology. During a legacy migration, a planned and recorded test double is an acceptable interim.
9. **Do not impose layers inside the app.** There is no "ports layer" either; ports are the app's edge.
10. **Keep to a few ports** (Cockburn met two to four), grouped by conversation. *Prevents:* one port per table, or one per method.

A port is any contract the language can express: an interface, protocol, trait, function type, record of functions, or a message schema between services. The table in [LEGACY.md](LEGACY.md#7-a-port-in-any-language-or-paradigm) covers each paradigm.

Say so when the pattern does not pay. A thin CRUD layer with no rules, a script, or a prototype usually does not need it.

## Workflows

**A. New app or feature.** List the driving and driven actors, tests included. Define purpose-named ports in the app's types, with honest sync/async behaviour and error results. Write acceptance tests against the driving port with in-memory driven adapters, and implement until they pass. Then add the real adapters one side at a time, with contract tests ([TESTING.md](TESTING.md)). Write the configurator last. In an existing non-hexagonal app, do this for the new feature only, and wire it in the existing bootstrap.

**B. Refactoring existing code.** Do not rewrite, and do not reorganize folders first.
1. Label existing code with roles where it sits.
2. Add characterization tests at the outermost entry point.
3. Pick one dependency the rules call directly, and define a driven port for just what the rules need.
4. Wrap the existing code as the first production adapter, and add an in-memory double.
5. Pull the rules inward behind the port. The old entry point becomes a driving adapter.
6. Move the wiring into the configurator.
7. Gate with the checker's baseline.

Details: [LEGACY.md](LEGACY.md).

**C. Review.** Run the checker, then read the ports by hand for what it cannot see: technology names, technology types in signatures, logic in adapters, adapters calling adapters, the app choosing its own adapters ([MISCONCEPTIONS.md](MISCONCEPTIONS.md)). Report each finding with its rule number and the smallest fix.

## Checker

`scripts/check_hexagon.py` (Python 3.8+, standard library only) reports imports from the app into adapter paths or forbidden packages. It covers Python, JS/TS, Go, Java/Kotlin/Scala and C#.

```bash
python3 <skill-dir>/scripts/check_hexagon.py --app src/app --adapters src/adapters --adapters src/main.ts \
  --forbid express --forbid pg --exclude '**/*.test.ts'
# Existing codebase: record today's violations once, then fail only on new ones.
python3 <skill-dir>/scripts/check_hexagon.py --app src/app --adapters src/adapters --write-baseline hexagon-baseline.json
python3 <skill-dir>/scripts/check_hexagon.py --app src/app --adapters src/adapters --baseline hexagon-baseline.json
```

- **Flags:** `--app` and `--adapters` repeat. Take `--forbid` prefixes from the dependency manifest. When the app and adapters share folders, rely on `--forbid`.
- **Skipped by default:** colocated tests (use `--exclude`) and build or vendor directories inside the app (pass `--no-default-skip` to scan them).
- **Other languages, or no Python:** use the ecosystem tools listed in LEGACY.md, or search imports by hand.
- **Limits:** the checker proves dependency direction only.

## Reference files

- [PORTS.md](PORTS.md): naming, granularity, signatures, errors, async.
- [TESTING.md](TESTING.md): the four-stage sequence, test doubles, contract tests.
- [LEGACY.md](LEGACY.md): adopting the pattern in existing systems, ports in any paradigm, enforcement tools.
- [MISCONCEPTIONS.md](MISCONCEPTIONS.md): mistakes to look for in review.
