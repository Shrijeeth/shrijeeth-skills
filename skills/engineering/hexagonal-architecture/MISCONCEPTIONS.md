# Misconceptions and common mistakes

Each entry says how to spot the mistake and how to fix it. Rule numbers refer to [SKILL.md](SKILL.md).

## About the pattern itself

**"It is a layered architecture: domain, ports, adapters."**
No. The pattern is about inside vs outside. Garrido de Paz: the pattern "says nothing about layers", and "ports belong to the application". There is no "ports layer". Fix: keep ports inside the app's source tree.

**"The inside must be DDD (entities, aggregates, domain services)."**
The pattern says nothing about the inside's structure. A transaction script, a functional core, or a DDD model all qualify. Fix: choose the inside's structure for its own reasons.

**"Six sides means six ports."**
The hexagon is only a drawing that leaves room for more ports than a two-sided layer picture. The number of sides means nothing.

**"Hexagonal, Onion and Clean are the same thing."**
They share the inward dependency rule. Onion (Jeffrey Palermo, 2008) and Clean (Robert C. Martin, 2012) came later and add rings that prescribe the inside. Hexagonal prescribes only the boundary. Do not import Clean's ring names (entities, use cases, interface adapters) and call the result hexagonal.

**"It needs a DI framework."**
The configurator can be twenty lines of plain wiring in `main`. Cockburn mentions Spring only as one way to configure.

## In ports

**Technology-named ports** (`DatabasePort`, `S3Port`, `KafkaProducer`). Rule 3. Spot: the name or operations would change if the vendor changed. Fix: rename by purpose, reshape operations around what the app asks for.

**Ports shaped like tables or CRUD** (`insertOrderRow`, `updateOrder(fields)`, one port per entity). Spot: a use case needs three port calls plus app-side joins. Fix: operations in business intent (`saveOrder(order)`, `findOpenOrdersFor(customer)`).

**Technology types leaking through ports** (ORM entities, `HttpRequest`, `pg.PoolClient`, `botocore` exceptions). Rule 5. Spot: the app imports adapter types only for signatures. Fix: app-owned value types and app-owned error types; map in the adapter.

**Ports declared outside the app** (in `infrastructure/` or next to the adapters). Rule 2. Spot: the app imports its own port from an adapters package. Fix: move the interface into the app.

**An interface for every class.** Only ports are interfaces. Internal collaborators do not need them.

## In adapters

**Business logic in adapters.** Rule 4. Spot: discount rules in SQL, eligibility checks in a controller, retry-until-business-condition loops in an HTTP client. Fix: move the decision into the app; the adapter returns raw facts.

**Input validation vs business validation.** Driving adapters *should* reject malformed input (not a number, missing field) because that is translation at a trust boundary. Business validation (amount over credit limit) belongs in the app. Do not remove trust-boundary validation in the name of the pattern.

**Driving adapter calls a driven adapter directly** (controller uses repository). Rule 6. Fix: route through a driving port, even when the app does little; that gives the operation one home when rules arrive.

**Adapters picked inside the app** (`if env == "prod": PostgresStore() else ...`). Rule 7. Fix: pass the adapter in (constructor, function argument, or a legacy default while migrating); choose in the configurator.

## In tests

**Mocking framework internals instead of ports.** Spot: tests patch ORM sessions, `requests.get`, or `fetch`. Fix: a driven port with an in-memory adapter.

**No test adapter for a port.** Rule 8. The seam is hypothetical until a second adapter exists. Fix: write the in-memory double and a contract test.

**Doubles that drift from reality.** Spot: green unit tests, red production. Fix: run the same contract suite against the double and the real adapter.

## In scope

**Applying it everywhere.** A thin CRUD service over one database pays the indirection cost with nothing to protect. Fix: use the pattern where there are business rules or more than one driver, or a driven technology that may change. See "When not to use it" in [SKILL.md](SKILL.md).

**Big-bang rewrite, or reorganizing folders first.** Fix: move one seam at a time behind characterization tests (Workflow B in [SKILL.md](SKILL.md), details in [LEGACY.md](LEGACY.md)).

**All-or-nothing adoption.** Spot: the team refuses to start because the codebase has hundreds of violations. Fix: baseline the checker and ratchet; a partial hexagon with a recorded boundary is a valid state.
