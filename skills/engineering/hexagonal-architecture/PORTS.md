# Designing ports

A port is a purposeful conversation between the app and the outside. Its protocol is an interface the app owns.

## Naming

Name the port so it reads "this port is _for_ …ing": a verb ending in "-ing", from the app's point of view.

Sources: Cockburn's 2005 article only asks for interfaces designed "by purpose rather than by technology"; it names no convention, and its own sample uses `RateRepository`. The "for …ing" form comes from Juan Manuel Garrido de Paz (2018), whose examples are "for adding products to the shopping cart" and "for sending notifications". The code sample for his book with Cockburn reportedly uses `For…` interface names such as `ForCalculatingTaxes`.

The names below are this skill's illustrations, not from the sources:

| Avoid | Why | Prefer |
|---|---|---|
| `PostgresPort`, `SmtpPort` | Names a technology | `ForStoringCustomers`, `ForNotifyingCustomers` |
| `StripeGateway` | Names a vendor | `ForChargingPayments` (or `PaymentGateway`) |
| `RestController`, `Api` as a port | Names a driving adapter, not a purpose | `ForPlacingOrders` |
| `UserRepository` with `insert/update/select` | The name is fine; the operations are table-shaped | Keep the name, reshape to `save(customer)`, `findByEmail(email)` |

Name adapters by technology and port, so the pair is obvious: `PostgresCustomerStore implements ForStoringCustomers`, `HttpOrderAdapter` uses `ForPlacingOrders`, `InMemoryCustomerStore` for tests.

Many codebases already call driven ports `XRepository` or `XGateway`. That is acceptable when `X` is a business concept (not a vendor) and the operations are purpose-shaped; Cockburn's own 2005 sample names its driven port `RateRepository`. Do not rename working code just for the "For" prefix; fix the shape first. (This last point is this skill's advice, not a source's.)

## Granularity

- Cockburn's observation: "two, three, or four" ports is what he met in practice. His weather-alert system had four: alert feed in, notifications out, admin UI, subscriber database. Choosing a "wrong" number did not appear to cause harm.
- Garrido de Paz allows the other extreme: one driving port per use case, following single responsibility.
- Recommendation: start with **one driving port per group of related use cases a single kind of actor uses**, and **one driven port per kind of thing the app needs** (storing customers, sending notifications, getting rates). Split a port when two adapters would implement disjoint halves of it. Merge ports that always change together.

Bad splits to avoid:

- One port per database table or entity. That is the database's shape, not the app's.
- One port per framework concept (`ControllerPort`, `ListenerPort`).
- A single `Gateway` that holds everything outside the app.

## Signatures

- **App types only.** Parameters and results are the app's own value types or primitives. Never an ORM entity, `Request`/`Response`, `ResultSet`, SDK model, or driver connection.
- **Intent, not mechanics.** `findOverdueInvoices(asOf)` beats `query(filter)`. A driven port asks for what the rule needs; the adapter decides how.
- **Async honestly.** If any production adapter does I/O, make the port async (`Promise`, `async def`, channels, `CompletableFuture`). Test doubles can return immediately. A sync port with an async adapter forces blocking hacks later.
- **Errors in the app's language.** Declare the failures the app cares about (`CustomerNotFound`, `PaymentDeclined`, `RatesUnavailable`) as part of the port. The adapter catches `SQLException`, HTTP 503, or SDK errors and translates them. Nothing vendor-specific escapes the adapter.
- **Transactions and units of work.** If a use case must be atomic across several driven calls, expose that need through a port (`ForRunningInATransaction`, or one coarser operation) instead of passing a connection through.

## Driving port vs plain app object

In many languages the driving port is simply the public interface of the app's use-case objects. An explicit interface is worth writing when:

- a driving adapter is tested against a stub app (see [TESTING.md](TESTING.md)), or
- several app implementations exist (rare).

Otherwise the app's public entry points (methods, functions, or module exports) are the driving port. Do not add an interface per class or module inside the app; only ports need to be interfaces.

## What is not a port

- Internal collaborators inside the app. Split them however you like, but they are not ports and need no adapters.
- Logging and metrics, usually. Treat them as a driven port only when the business cares about the event (an audit trail is a port; debug logs are not).
- Configuration values. The configurator passes plain values in (constructor or function arguments).
