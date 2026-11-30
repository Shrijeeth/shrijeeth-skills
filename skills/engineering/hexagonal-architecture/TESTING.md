# Testing a hexagonal app

The pattern's main payoff is that the whole app runs in "a fully isolated mode" (Cockburn): tests drive it through its driving ports while test doubles stand in for every driven actor.

## The four-stage sequence

Cockburn's 2005 article and Garrido de Paz's article both describe this order. Each stage swaps one side for real, so when something breaks you know which side broke it.

| Stage | Driving side | Driven side | What it proves |
|---|---|---|---|
| 1 | Test cases | Test doubles | The business rules. Fast, no infrastructure. Most tests live here. |
| 2 | Real driving adapters (UI, HTTP, CLI) | Test doubles | The driving adapters translate correctly. Demo-able without a database. |
| 3 | Test cases | Real driven adapters (test database, sandbox APIs) | The driven adapters honor their ports. |
| 4 | Real | Real | The configurator wires it all. A few smoke tests. |

Build in that order when starting fresh. In an existing system, start with characterization tests at today's entry points (see [LEGACY.md](LEGACY.md)), then reach stage 1 for each piece of code you pull inward before touching anything else.

## What to test where

**Acceptance tests at the driving port (stage 1).** Build the app with in-memory test doubles and call the driving port the way an actor would. Assert on results and on what the doubles recorded. These tests name behaviour in business terms and survive any adapter change.

**Driven adapter contract tests (stage 3).** Write one test suite per driven port, parameterised by a factory. Run it against the in-memory test double and against the real adapter. This is what keeps the double honest: if the double passes and Postgres fails, either the adapter has a bug or the double is lying. (Contract tests are a standard technique, not part of Cockburn's text, but they are the practical way to prove rule 8.)

**Driving adapter tests (stage 2).** Give the driving adapter a stub app (a tiny implementation of the driving port that returns canned results or throws app errors). Check translation only: status codes, parsing, input validation at the trust boundary, error mapping. No business rules here.

**Configurator smoke tests (stage 4).** Start the real thing once, hit one path per adapter. Keep these few; they are slow.

**Unit tests inside the app.** Allowed for intricate internal logic, but they are a choice of the inside, not something the pattern requires. Prefer testing through the driving port.

## Test doubles: fakes over mocks

At a driven port, prefer a working in-memory adapter (a fake) to a per-test mock that scripts calls:

- A fake keeps state (`InMemoryOrderStore` holding a map), so tests read like behaviour, not call sequences.
- A fake is reused across all tests and covered by the contract suite. A scripted mock is neither.
- Use a recording double for outbound one-way messages (`RecordingNotifier` keeping a list of what was sent), and assert on the list.

Keep test doubles outside the app's production source (a `test/doubles/` or `testing/` package), or in an adapters package if other teams also need them.

## Smells that show up in tests

- **Acceptance tests need a database or HTTP server to run.** A driven dependency bypasses a port.
- **Tests mock ORM sessions or HTTP clients.** The app touches technology directly; add a driven port.
- **A driving adapter test asserts on business outcomes.** Logic leaked into the adapter.
- **The in-memory double is hard to write.** The port is shaped like its technology. Reshape it around what the app needs.
