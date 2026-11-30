# Hexagonal Architecture (Ports and Adapters)

A guide for people. The agent skill lives in [skills/engineering/hexagonal-architecture](../../../skills/engineering/hexagonal-architecture/SKILL.md). It holds the rules, workflows and checker an agent follows. This page explains the ideas behind them.

## The idea in one paragraph

Alistair Cockburn described the pattern in 2005. His stated intent: allow an application to be driven equally by users, programs, automated tests, or batch scripts, and to be developed and tested in isolation from its eventual run-time devices and databases. The asymmetry that matters is **inside versus outside**, not top versus bottom. Business rules live inside. Everything that talks to the world lives outside: UI, HTTP, CLI, queues, databases, email, other services, even the clock. The inside talks to the outside only through **ports** it owns, and the outside plugs in through **adapters**.

```
   driving side (they call the app)          driven side (the app calls them)

   [ Web UI ] --adapter--\                 /--adapter-- [ Database ]
   [ CLI    ] --adapter---> ( port )  APP  ( port ) <---adapter-- [ Email ]
   [ Tests  ] --adapter--/                 \--adapter-- [ Payments API ]

   The app depends on its ports only. Adapters depend on the app.
```

## The problem it solves

Cockburn names two failures with one cause:

- **Business logic leaks into the UI**, so it can only be tested through the UI. It cannot be driven by another program or a batch job.
- **Business logic is tied to the database**, so developers are blocked when the database is down, slow to set up, or being replaced.

Promises to "keep logic out of this layer" decay, because nothing detects violations. The pattern turns the boundary into code, the ports, that can be checked.

## Vocabulary

| Term | Meaning | Origin |
|---|---|---|
| App, or hexagon | The code inside the boundary: the business rules. | Cockburn 2005 ("application") |
| Driving (primary) actor | Something that starts a conversation with the app: a person, another program, a test, a scheduler. | Cockburn 2005 |
| Driven (secondary) actor | Something the app starts a conversation with: a database, a mail server, a payment provider. | Cockburn 2005 |
| Driving port | The interface the app offers: its API. | Cockburn 2005 |
| Driven port | The interface the app requires: its SPI. Declared by the app, implemented outside. | Cockburn 2005 |
| Adapter | Translates between a technology and a port. Driving adapters use ports; driven adapters implement them. | Cockburn 2005 |
| Configurator (composition root) | The one place that builds the adapters and wires them to the app, usually `main`. | Cockburn's later work; the 2005 article has a "configurable dependency" |
| "For…ing" port names | Read a port as "this port is *for* doing something": `ForPlacingOrders`. | Garrido de Paz (2018); the 2024 book |

## Why each rule exists

The skill lists ten rules. Here is the reasoning behind each.

1. **Dependencies point inward.** If the app imports the database driver, you cannot run it without the database, which is the original problem.
2. **Ports belong to the app.** If ports are written in a vendor's terms, the vendor's model leaks into the business rules through the back door.
3. **Name ports by purpose.** Cockburn's weather-alert team found that designing interfaces "by purpose rather than by technology" let them add an HTTP feed and email notifications as new adapters, without touching the app.
4. **Adapters only translate.** Logic in an adapter is logic that tests through the port cannot reach.
5. **No technology types across a port.** An ORM entity in a port signature ties every caller to the ORM.
6. **Adapters don't talk to each other.** A controller calling a repository directly skips the app, so rules added later have nowhere to live.
7. **Only the configurator wires.** If the app chooses its own adapters, you cannot swap them for tests.
8. **Two adapters per port.** A port with only one implementation is a hypothetical seam. The in-memory test adapter is what proves it real.
9. **The inside is unprescribed.** Layers, domain-driven design or a transaction script: the pattern says nothing about the inside, and that freedom is deliberate.
10. **Few ports.** Cockburn met two to four ports in practice. One per table, or one per method, recreates the database's shape.

## How it relates to other architectures

- **Onion** (Jeffrey Palermo, 2008) and **Clean Architecture** (Robert C. Martin, 2012) came later. They share the inward dependency rule and add rings that prescribe the inside. Hexagonal prescribes only the boundary.
- **Domain-driven design** is a good fit for the inside, but it is not required.
- **The Dependency Inversion Principle** is the mechanism behind driven ports: the app defines the abstraction, and the database adapter depends on it.

## When it is not worth it

The pattern costs indirection and mapping code. It pays off when there are real business rules worth testing in isolation, several things drive the app, or a driven technology may change. For a thin CRUD layer over one database with no rules, a throwaway script or a prototype, it usually is not worth it.

## Further reading

- [EXAMPLES.md](EXAMPLES.md): Cockburn's discount example, end to end in TypeScript and Python.
- [REFERENCES.md](REFERENCES.md): the sources, and where each claim comes from.
