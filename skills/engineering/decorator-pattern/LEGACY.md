# Decorators in existing and legacy code

Decorators are one of the safest ways to change legacy behaviour: the old code stays untouched, and the new behaviour sits beside it and can be switched off by changing the wiring. Wikipedia notes they can also specialize objects that cannot be subclassed, and refactoring.guru notes that wrapping is the only way to reuse a `final` class's behaviour. The techniques below are this skill's advice, drawing on the dependency-breaking ideas in Michael Feathers' _Working Effectively with Legacy Code_.

## 1. Pin behaviour first

Write characterization tests through the interface you are about to decorate, recording current behaviour, bugs included. Re-run them with the decorator in place and its added behaviour disabled. They must still pass.

## 2. When there is no interface

Clients depend on a concrete class (`new OrderService()`, or a parameter typed `OrderService`).

- **Extract an interface** with only the methods clients call (most IDEs automate this). Point clients at it. The old class implements it unchanged, and the decorator implements it too.
- **Cannot touch the clients?** In languages that allow it, subclass and forward as a temporary bridge: `class LoggingOrderService extends OrderService` holding a separate `OrderService` and overriding *every* public method. This breaks rule 3, so treat it as a transition step. The checker flags it as a warning to clear later; a baseline keeps it visible without blocking CI.
- **Functions or modules instead of classes:** wrap at the import or registration boundary. Export `withRetry(legacyFetch)` under the old name, or re-bind the module attribute at startup in a single, documented place.

## 3. Static calls and singletons

Code calls `PaymentGateway.charge(...)` or `Config.getInstance()` directly.

- Introduce an instance seam: a small interface plus an adapter that calls the static method. Change call sites to use an injected instance, defaulting to the adapter so existing callers keep working.
- Decorate the adapter. The static code never changes.

## 4. Final, sealed, third-party and generated classes

Prefer wrapping them. Change one only if your team owns it and the change is small and safe; third-party and generated code is never edited. If they implement an interface, decorate that. If not, define your own role interface, write a thin adapter to the class, and decorate the adapter.

## 5. Objects created by frameworks

When the framework constructs the object, decorate at its extension point instead of in `main`:

- **DI containers:** Scrutor `Decorate<,>` and Autofac `RegisterDecorator` (.NET); in Spring, a `@Primary` bean that wraps the qualified original, or a `BeanPostProcessor`; in Guice, a provider method that returns the wrapped instance.
- **HTTP stacks:** middleware or filters (servlet filters, ASP.NET middleware, Express/Koa, Rack, WSGI/ASGI middleware), which are decorators over the handler.
- **Clients and SDKs:** most expose interceptors or handlers (OkHttp interceptors, `HttpMessageHandler` delegating handlers, gRPC interceptors, botocore event hooks). Prefer those to wrapping the whole SDK.

## 6. Using decorators to evolve a legacy system

- **Observe before changing:** add a logging or metrics decorator to learn how a legacy component is really used.
- **Feature toggles:** a decorator that routes to new or old behaviour per request, with the toggle read from config at the composition root.
- **Shadowing:** a decorator that calls both the old and new implementations, returns the old result, and logs differences. Remove it when they agree.
- **Gradual replacement:** wrap the legacy service, move one operation at a time into the decorator's own implementation, and stop forwarding it. When nothing is forwarded any more, the decorator has become the replacement and the legacy class can go. (This deliberately stops being a decorator; record when it does.)

## 7. When to stop

Stop adding decorators when a stack gets harder to follow than the code it protects. Signs (rules of thumb, not from the sources): more than four or five layers, order that only one person understands, or decorators that exist for one caller. Then fold the rarely varied ones back into the component, or use a framework mechanism such as middleware or interceptors. When a gradual replacement (section 6) no longer forwards anything, rename it and remove the legacy class: it is no longer a decorator.

## 8. Ratchet

Run the checker with a baseline so existing gaps are tolerated while new ones fail:

```bash
python3 <skill-dir>/scripts/check_decorators.py --root . --write-baseline decorators-baseline.json
python3 <skill-dir>/scripts/check_decorators.py --root . --baseline decorators-baseline.json --warnings-only --fail
```
