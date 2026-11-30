---
name: hexagonal-architecture
description: Design, refactor, or review code with Hexagonal Architecture (Ports and Adapters, Alistair Cockburn). Use when the user mentions hexagonal architecture, ports and adapters, driving or driven adapters, primary or secondary adapters, wants business logic isolated from the database, UI, framework or vendor SDKs, wants the app testable without infrastructure, wants to swap a database or provider, is modernizing or untangling a legacy codebase, or asks where a port, adapter, or wiring code should go.
---

# Hexagonal Architecture (Ports and Adapters)

Cockburn's intent, from the 2005 article: allow an application to be driven equally by users, programs, automated tests, or batch scripts, and to be developed and tested in isolation from its eventual run-time devices and databases.

The one idea: the asymmetry that matters is **inside vs outside**, not top vs bottom. Business logic lives inside. Everything that talks to the world (UI, HTTP, CLI, queues, databases, email, other services, the clock) lives outside. The inside talks to the outside only through **ports** it owns, and the outside plugs in through **adapters**.

## Vocabulary

Use these terms exactly, so the code, the conversation, and the folder names agree.

Where they come from: ports, adapters, primary/secondary and driving/driven are in Cockburn's 2005 article. "Configurator" and the "For…ing" port names come later, from Garrido de Paz (2018) and the Cockburn and Garrido de Paz book (2024). The 2005 article has only a "configurable dependency" and says to design interfaces "by purpose rather than by technology". No source prescribes a folder layout; the one in [EXAMPLES.md](EXAMPLES.md) is a convention.

- **App** (the hexagon): the code inside the boundary. All business rules. Depends on nothing outside itself. _Avoid_: "core", "domain" as a synonym. The inside may contain a domain model, but the pattern does not require one.
- **Driving actor** (primary actor): something that starts a conversation with the app. A person through a UI, another program, a test, a scheduler.
- **Driven actor** (secondary actor): something the app starts a conversation with. A database, mail server, payment provider, message broker.
- **Driving port**: an interface the app **offers**: the app's API. Implemented by the app.
- **Driven port**: an interface the app **requires**: its SPI. Declared by the app, implemented outside.

  "Interface" means any contract the language can express: an interface, protocol, trait, abstract class, function type, record of functions, or a message schema between services. See the table in [LEGACY.md](LEGACY.md#7-a-port-in-any-language-or-paradigm).
- **Driving adapter**: translates a driving actor's technology (HTTP request, CLI args, queue message, test case) into a call on a driving port. It **uses** the port.
- **Driven adapter**: translates a driven port's calls into a technology (SQL, SMTP, REST). It **implements** the port.
- **Configurator** (composition root): the one place that builds the driven adapters, hands them to the app, and gives the app to the driving adapters. Usually `main`. The only code that knows the concrete implementations on both sides. In a framework, the framework's DI or bootstrap configuration can play this role. Where the configurator gets its config (env vars, one place, read at startup) is a twelve-factor concern: call the Skill tool with "twelve-factor-app".
- **Test double**: a driven adapter written for tests, usually in memory. It is a real adapter for the port, not a mocking trick.

## The rules

These are the invariants of the target state. A design that breaks one is not hexagonal, whatever its folders are called. In an existing system, move toward them one slice at a time and never make the boundary worse; see [LEGACY.md](LEGACY.md).

1. **Dependencies point inward.** The app imports nothing from adapters, frameworks, ORMs, SDKs or drivers. Adapters depend on the app's ports. The app depends on nothing outside itself except the language, its standard library, and small libraries that carry no I/O or framework (date, money or collection utilities).
2. **Ports belong to the app.** They live inside the app's source, in the app's language, with the app's own data types. Never in an `infrastructure/` package, never shaped like a vendor API.
3. **Shape and name ports by purpose, not technology.** Not `DatabasePort`, `KafkaPort`, `StripeGateway`. A purpose-shaped port survives a technology change; Cockburn's weather-alert team gained exactly that when they started designing interfaces "by purpose rather than by technology". For new ports, prefer the "for …ing" form (`ForPlacingOrders`, `ForGettingTaxRates`), a convention from Garrido de Paz. Existing purpose-shaped names such as `RateRepository` (Cockburn's own 2005 sample) are fine; see [PORTS.md](PORTS.md).
4. **Adapters only translate.** No business rule lives in an adapter. If deleting an adapter would delete a rule, the rule is in the wrong place.
5. **Nothing technology-specific crosses a port.** No ORM entities, HTTP request objects, SDK error types, or driver connections in port signatures. Map at the adapter.
6. **Adapters do not talk to each other.** A driving adapter calls the app, never a driven adapter directly.
7. **Only the configurator wires.** The app never constructs or imports an adapter, reads env vars to pick one, or calls a service locator.
8. **Each port has at least two adapters: one for tests, one for production.** The test adapter is what makes the seam real. If you cannot write an in-memory adapter for a driven port, the port is shaped like its technology (see rule 5). While migrating a legacy area, the production adapter alone, with the test double planned and recorded, is an acceptable interim.
9. **The inside is unprescribed.** The pattern says nothing about layers, DDD, entities or services inside the hexagon. Do not invent a "ports layer" between the app and adapters; ports are the app's edge, not a layer.
10. **Few ports.** Cockburn found two to four in practice. Group operations by the conversation they belong to, not one port per table and not one per method. See [PORTS.md](PORTS.md).

## When not to use it

Say so plainly when it does not pay. The pattern costs indirection and mapping code. It earns that back when there are real business rules worth testing in isolation, or when more than one thing drives the app or a driven technology may change. It is usually not worth it for a thin CRUD layer over one database with no rules, a throwaway script, or a prototype. You can still keep the app free of framework imports there without creating ports.

## Workflows

Pick the one that matches the request.

### A. Designing a new app or feature

These steps assume you can choose the structure. To add a feature to an existing app that is not hexagonal, apply them to the new feature only: define its ports, build its app code behind them, wire it in the existing bootstrap code (which plays the configurator), and leave the rest of the codebase alone. Workflow B covers moving old code.

1. **List the actors.** Write down every driving actor (who or what starts conversations) and every driven actor (what the app needs from the world). Include tests as a driving actor.
2. **Draw the ports.** For each group of related conversations, name a port by its purpose ("For…ing…" works well). Define its operations in the app's vocabulary with the app's types. Decide sync or async and the error results from what the production adapter will really do (network calls fail, take time).
3. **Build test-to-test first.** Write acceptance tests that drive the driving port, with in-memory test doubles at every driven port. Implement the app until they pass. No framework, database or server yet.
4. **Add real adapters one side at a time.** Real driving adapters with test doubles behind. Then contract tests that run the same suite against the test double and the real driven adapter. Then everything real. See [TESTING.md](TESTING.md).
5. **Write the configurator last.** Plain wiring (constructor or function arguments) is enough. A DI container is optional.

### B. Refactoring an existing codebase toward hexagonal

Do not rewrite, and do not reorganize folders first. Move one seam at a time, keeping the tests green after each step. [LEGACY.md](LEGACY.md) covers the details: framework-heavy code, rules in the database, languages without interfaces, and dependency-breaking techniques.

1. **Map and pin.** Label existing code with roles (app, driving adapter, driven adapter, configurator) where it already sits. Add characterization tests at the outermost entry point you can reach, so restructuring cannot change behaviour unnoticed.
2. **Find the rules.** Locate business decisions currently living in controllers, ORM models, SQL, or SDK callbacks.
3. **Pick one driven dependency** the rules call directly (a repository, an HTTP client, `Date.now()`). Define a driven port that expresses only what the rules need from it. If an existing interface (`OrderRepository`, `PaymentGateway`) already has purpose-shaped operations, keep it and its name; reshape it only where it leaks technology.
4. **Wrap the existing code** in a driven adapter implementing that port; the legacy implementation is the first production adapter. Write an in-memory test double too.
5. **Pull the rules inward** into app code that receives the port as a parameter (constructor, function argument, or a default that falls back to the legacy implementation until the configurator takes over). The old entry point (controller, handler, job) becomes a driving adapter that calls the app.
6. **Move wiring into the configurator.**
7. **Lock it in.** Run the dependency checker (below) with a baseline wherever checks already run (CI, a pre-commit hook, or by hand before a release), so existing violations are tolerated but new ones fail. Re-baseline as violations get fixed.

### C. Reviewing code for hexagonal violations

1. Identify where the app code is, where the adapters are (in a legacy codebase these may be mixed in the same folders; map roles first), and the infrastructure packages in the project's manifest (`package.json`, `pyproject.toml`, `go.mod`, `pom.xml`, …).
2. Run the dependency checker against them.
3. Read the ports by hand for the violations a script cannot see: technology names, technology types in signatures, logic in adapters, adapters calling adapters, the app picking its own adapters. The full list is in [MISCONCEPTIONS.md](MISCONCEPTIONS.md).
4. Report each finding with the rule number it breaks and the smallest fix.

## Dependency checker

`scripts/check_hexagon.py` (in this skill's directory, Python 3.8+, standard library only) checks rule 1: it reports every import inside the app that reaches into an adapter directory or a forbidden infrastructure package. It understands Python, JavaScript/TypeScript, Go, Java/Kotlin/Scala and C#.

```bash
python3 <skill-dir>/scripts/check_hexagon.py \
  --root . \
  --app src/app \
  --adapters src/adapters \
  --forbid express --forbid pg --forbid @aws-sdk \
  --exclude '**/*.test.ts'

# In an existing codebase: record today's violations once, then fail only on new ones.
python3 <skill-dir>/scripts/check_hexagon.py --app src/app --adapters src/adapters --write-baseline hexagon-baseline.json
python3 <skill-dir>/scripts/check_hexagon.py --app src/app --adapters src/adapters --baseline hexagon-baseline.json
```

- `--app` and `--adapters` repeat; `--adapters` may also name the configurator file so the app cannot import it.
- `--forbid` takes package or module prefixes (`sqlalchemy`, `django`, `org.springframework`, `github.com/jackc/pgx`). Pick them from the project's dependency manifest: frameworks, ORMs, drivers, vendor SDKs.
- `--exclude` takes globs relative to `--root`; use it for tests colocated inside the app, since a test is a driving actor and may import adapters.
- `--write-baseline FILE` records today's violations; `--baseline FILE` then fails only on new ones. Use this to adopt the checker in an existing codebase without fixing everything first.
- `--json` prints machine-readable findings. Exit code is `0` when clean, `1` on violations, `2` on bad arguments.
- When the app and adapters share folders, lean on `--forbid`: it needs no folder boundaries.
- For other languages, or richer rules such as "adapters must not import each other", use the ecosystem's own tool (ArchUnit, import-linter, dependency-cruiser, depguard, NetArchTest, Deptrac, Packwerk) or separate build modules. See [LEGACY.md](LEGACY.md#8-enforce-without-stopping-the-world).

- Inside each `--app` path, directories that usually hold dependencies or build output (`node_modules`, `vendor`, `build`, `dist`, `bin`, `target`, `obj`, …) are skipped. Pass `--no-default-skip` if a legacy app keeps source in one of them.
- Languages the checker does not parse (Rust, Swift, PHP, Ruby, C/C++, COBOL and others): use an ecosystem tool from LEGACY.md if one exists, or search the app's imports or includes by hand for adapter paths and infrastructure packages. Without Python, do the same search by hand.

The checker proves direction only. It cannot judge port naming, signature leaks, or logic in adapters; review those by hand.

## Reference files

- [PORTS.md](PORTS.md): naming, granularity, signatures, errors, async, and what goes across a port.
- [TESTING.md](TESTING.md): the four-stage development sequence, test doubles, contract tests, and what to test where.
- [LEGACY.md](LEGACY.md): adopting the pattern in existing systems: mapping roles, safety nets, framework- and database-heavy code, ports in any paradigm, ratcheting enforcement, when to stop.
- [EXAMPLES.md](EXAMPLES.md): Cockburn's discount example end to end in TypeScript and Python, with a folder layout.
- [MISCONCEPTIONS.md](MISCONCEPTIONS.md): common mistakes, how to spot them, how to fix them.
- [REFERENCES.md](REFERENCES.md): primary sources and further reading.
