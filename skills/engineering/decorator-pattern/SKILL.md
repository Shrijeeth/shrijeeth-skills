---
name: decorator-pattern
description: Apply, refactor toward, or review the Decorator pattern (object wrappers that add behaviour without changing a class). Use when the user wants to wrap an object or client to add cross-cutting behaviour while keeping its interface, asks about decorators or wrappers, has a subclass explosion from combining optional features, or needs to extend a final or third-party class.
---

# Decorator pattern

A decorator implements the same interface as the object it wraps, holds a reference to it, forwards every call, and adds one responsibility before or after forwarding. Decorators stack: `Metrics(Retry(Cache(client)))`. This is not the Python, TypeScript or Java "decorator" language feature, which changes a definition for every caller ([LANGUAGES.md](LANGUAGES.md)).

Background, vocabulary and comparisons for humans: [docs/engineering/decorator-pattern](https://github.com/Shrijeeth/shrijeeth-skills/tree/main/docs/engineering/decorator-pattern).

## Rules, and the mistake each prevents

1. **Keep the wrappee's interface.** If the interface changes it is an Adapter; if it gets simpler, a Facade.
2. **Forward every operation, including ones with a default or inherited body.** These are Java/C#/Kotlin default interface methods and concrete methods on an abstract base. *Prevents:* calls that silently skip the wrapped object. The compiler accepts this bug; `check_decorators.py` finds it.
3. **Wrap the interface; do not extend the concrete class you wrap.** *Prevents:* inherited methods acting on the decorator's own state. In legacy code where clients cannot change yet, subclass-and-forward is a temporary bridge ([LEGACY.md](LEGACY.md)).
4. **One responsibility per decorator.** Logging, caching and retrying are three decorators, not one.
5. **Compose outside.** The composition root builds the stack. A decorator never creates its own wrappee.
6. **State the order and why.** `Retry(Cache(x))` is not `Cache(Retry(x))`. Put authorization before caching, compression inside encryption, and metrics outermost ([IMPLEMENTATION.md](IMPLEMENTATION.md#order)).
7. **Never rely on identity or concrete type.** A wrapped object breaks `instanceof`, casts and reference equality.
8. **Forward lifecycle and errors honestly.** Pass through close, dispose, flush, cancellation and async results. Let the wrappee's errors through unless handling them is the decorator's job, and document it when it is.

**Use something else** when:
- the core algorithm changes (Strategy);
- a handler may stop the request (Chain of Responsibility);
- the wrapper controls access or lifecycle (Proxy);
- there is one fixed combination (just change the class).

## Workflows

**A. Add behaviour to existing code.** For functions, the interface is the signature and the decorator is a wrapper function.
1. Find the interface clients depend on, or extract one with only the operations they use.
2. Pin behaviour with tests, or with a logging-only decorator if the code cannot be tested yet.
3. Write one decorator that forwards every operation.
4. Test it against a fake wrappee: forwarding, errors, lifecycle, and the added behaviour.
5. Wire it at the composition root in an explicit order.
6. Check forwarding with the checker, or by listing every operation by hand.

**B. Subclass explosion.** Keep the base behaviour as the component and turn each feature into a decorator. Replace each combination subclass with a composition in a factory, keeping the old names as factory functions while callers migrate.

**C. Review.** Run the checker, then check rules 1 to 8 by hand. Report each finding with its rule number and the smallest fix.

## Checker

`scripts/check_decorators.py` (Python 3.8+, standard library only) lists decorators and warns about forwarding gaps and decorators that extend the class they wrap. It covers Python, Java, Kotlin, C# and TS/JS. Kotlin `by` and Python `__getattr__` count as forwarding everything.

```bash
python3 <skill-dir>/scripts/check_decorators.py --root .
python3 <skill-dir>/scripts/check_decorators.py --root . --write-baseline decorators-baseline.json   # once, existing code
python3 <skill-dir>/scripts/check_decorators.py --root . --baseline decorators-baseline.json --warnings-only --fail
```

- **Limits:** types are matched by simple name within the scanned files, and `--no-default-skip` scans build and vendor directories.
- **Other languages, or no Python:** find constructors that take the type they implement, then check each one's forwarding by hand.
- **Intentional gaps:** an inherited template method that calls the decorator's own overrides may be fine. Delegate anyway when the wrappee may have its own version, or record why not.

## Reference files

- [IMPLEMENTATION.md](IMPLEMENTATION.md): base decorator, wide interfaces, async and streams, errors, identity, order, configuration, testing.
- [LANGUAGES.md](LANGUAGES.md): idioms in TS, Python, Java, Kotlin, C#, Go, Ruby and functional code; DI container support.
- [LEGACY.md](LEGACY.md): code without interfaces, static calls, final classes, framework-managed objects, evolving legacy systems with decorators.
