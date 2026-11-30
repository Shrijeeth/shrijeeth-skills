# Adopting hexagonal in an existing system

Most real use is not greenfield. Treat the rules in [SKILL.md](SKILL.md) as a **target you move toward slice by slice**, not a gate the whole codebase must pass. The one hard rule while adopting: every change leaves the boundary no worse than it found it (a ratchet).

## 1. Decide where it pays

Adopt it where business rules are valuable and painful: they change often, break often, or cannot be tested without a database, server, or vendor sandbox. Leave stable, dead, or pure-plumbing areas alone. A codebase that is hexagonal in its two most important use cases and plain elsewhere is a good outcome.

## 2. Map roles before moving files

The pattern is a dependency rule, not a folder tree. Label what already exists before changing anything:

| Existing code | Role |
|---|---|
| Controllers, route handlers, CLI commands, cron jobs, message/queue consumers, UI event handlers, webhook receivers, batch scripts | Driving adapters |
| DAOs, repositories, ORM queries, HTTP/SDK clients, file and FTP I/O, email senders, cache clients, `Date.now()`/`random` calls | Driven adapters (or calls that should become one) |
| The decisions: pricing, eligibility, state transitions, validation of business invariants, calculations | The app, wherever it currently sits |
| `main`, framework bootstrap, DI container config, service registration | Configurator |

Keep the current folder structure. Point `check_hexagon.py --app` at wherever the app code actually is (it accepts several paths). Write the map down (an `ARCHITECTURE.md` or an ADR) so later contributors and agents keep to it.

## 3. Get a safety net first

Before moving code, pin current behaviour with **characterization tests** at the outermost entry point you can reach (an HTTP call, a CLI run, a job invocation). Record what the system does today, bugs included, and do not fix behaviour in the same change as restructuring. Michael Feathers, _Working Effectively with Legacy Code_, is the standard reference for these techniques. Snapshot or golden-master tests are fine here; they get replaced by acceptance tests at the driving port once the port exists.

## 4. Choose the first seam

Pick one use case end to end, where either:

- the rule inside it is the thing people keep changing, or
- a driven dependency hurts (tests need a live database, a vendor migration is coming, a service is flaky).

Then follow Workflow B in [SKILL.md](SKILL.md). The legacy implementation becomes the **first production adapter**: wrap the existing DAO or client behind the port; do not rewrite it. The in-memory test double is the second adapter.

For replacing a whole system, use the Strangler Fig approach (Martin Fowler): build the new hexagon beside the old system and route one use case at a time to it until the old path is unused.

## 5. Techniques for breaking dependencies

- **Parameter with a legacy default.** Add the port as a constructor or function parameter that defaults to the existing implementation, so current callers keep working. Tests pass a double. Remove the default once the configurator wires it.
- **Extract the decision.** Pull the pure calculation out of a handler into a function that takes plain data and returns plain data. That function is already inside the hexagon; ports come later.
- **Wrap static and global access.** Singletons, static helpers, env reads, and clock calls become driven ports, or plain values the configurator passes in.
- **Return facts, decide inside.** When SQL or a client computes a business answer, make the adapter return raw facts and move the decision into the app.

## 6. Framework-heavy and database-heavy code

- **Active Record frameworks (Rails, Django, Laravel, and similar).** Models mix data, rules, and persistence. Two honest options:
  1. Full: the models stay in adapters, and the app works on plain objects that adapters map to and from.
  2. Pragmatic: keep framework models as data carriers, but put rules in plain functions or objects that receive data and driven ports, never querying on their own.
  Pick one per area and record it. Do not fight the framework everywhere: the framework's world is the adapters, and the app is plain code the framework calls.
- **Annotation and decorator frameworks (Spring, NestJS, JPA, ASP.NET).** Keep framework annotations in adapter and configurator code. The framework's DI setup can be the configurator.
- **Rules in the database (stored procedures, triggers, views with logic).** These are business rules living in a driven actor. Either move them out gradually, or accept them for now: give the procedure call a purpose-named port operation, and record the decision.
- **A database shared with other systems.** The schema is a contract you do not fully own. Keep it behind your driven port and cover the adapter with contract tests against the real schema.

## 7. A port in any language or paradigm

"Interface" means whatever contract the language can express. Injection means whatever passing mechanism it has.

| Paradigm | Port | Injection |
|---|---|---|
| Object-oriented (Java, C#, TypeScript, Kotlin, Swift, PHP) | interface, abstract class, protocol | constructor or setter, DI container in the configurator |
| Python, Ruby, plain JavaScript | `Protocol`/ABC, or a duck-typed object | constructor or function argument; contract tests do the enforcing that types cannot |
| Go, Rust | interface (declared where it is consumed), trait | struct field, function argument, generic parameter |
| Functional (Haskell, Elixir, Clojure, F#, functional TS) | function type, record or map of functions, behaviour, protocol | function argument, partial application, a reader or environment value |
| Procedural (C and similar) | header with a struct of function pointers | pass the struct, or link-time substitution in tests |
| Across processes or services | API or message schema the app owns (OpenAPI, protobuf, event schema) | configuration of endpoints and topics in the configurator |

## 8. Enforce without stopping the world

The checker fails on every existing violation, which a legacy codebase cannot fix in one go. Ratchet instead:

```bash
# once: record today's violations and commit the file
python3 <skill-dir>/scripts/check_hexagon.py --app <app paths> --adapters <adapter paths> --forbid <pkgs> \
  --write-baseline hexagon-baseline.json

# in CI: fail only on violations that are not in the baseline
python3 <skill-dir>/scripts/check_hexagon.py --app <app paths> --adapters <adapter paths> --forbid <pkgs> \
  --baseline hexagon-baseline.json
```

When it reports baseline violations as fixed, re-run `--write-baseline` so they cannot come back.

Where the project already has, or prefers, an ecosystem tool, use it instead; they also express richer rules (adapters must not import each other, for one):

| Ecosystem | Tool |
|---|---|
| Java, Kotlin | ArchUnit; Konsist (Kotlin) |
| .NET | NetArchTest, ArchUnitNET |
| JavaScript, TypeScript | dependency-cruiser, eslint-plugin-boundaries, ESLint `no-restricted-imports` |
| Python | import-linter |
| Go | depguard (golangci-lint), `internal/` packages |
| PHP | Deptrac |
| Ruby | Packwerk |
| Rust | separate crates in a workspace (the compiler enforces it); `cargo-deny` for banned crates |
| C, C++ | separate libraries or CMake targets with explicit link dependencies; include-what-you-use for include hygiene |
| No tool available | a scheduled `grep` of the app's imports or includes for adapter paths and infrastructure packages |
| Any compiled language | separate build modules (Maven/Gradle modules, .NET projects, Cargo crates, workspace packages), so the compiler refuses the wrong import |

## 9. A small legacy refactor

Before: the rule, the database, and the HTTP layer are one function.

```python
# handlers.py
@app.post("/orders/<id>/ship")
def ship(id):
    order = db.session.query(OrderModel).get(id)
    if order.status != "paid":
        return {"error": "not paid"}, 409
    order.status = "shipped"
    order.shipped_at = datetime.utcnow()
    db.session.commit()
    mailer.send(order.email, "Your order shipped")
    return {"ok": True}
```

After: the decision moves inside; the old code becomes adapters. Same behaviour, so the characterization test still passes.

```python
# app/shipping.py (inside: no framework, ORM, or mailer imports)
class NotPaid(Exception): ...

class Shipping:
    def __init__(self, orders, notifier, clock):
        self._orders, self._notifier, self._clock = orders, notifier, clock

    def ship(self, order_id):
        order = self._orders.get(order_id)
        if order.status != "paid":
            raise NotPaid(order_id)
        shipped = order.marked_shipped(at=self._clock.now())
        self._orders.save(shipped)
        self._notifier.order_shipped(shipped)
```

```python
# handlers.py (driving adapter: translation only)
@app.post("/orders/<id>/ship")
def ship(id):
    try:
        shipping.ship(id)
    except NotPaid:
        return {"error": "not paid"}, 409
    return {"ok": True}
```

`orders` wraps the existing SQLAlchemy code, and `notifier` wraps the existing mailer: the legacy code is now the production adapters. Tests use in-memory versions. Nothing else in the codebase had to move.

## 10. When to stop

Stop when what is left is thin translation, stable code nobody changes, or a part where the indirection would cost more than it saves. Record where the boundary is and where it deliberately is not, so a partial hexagon reads as a decision, not as decay.
