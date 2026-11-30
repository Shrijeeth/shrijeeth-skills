---
name: decorator-pattern
description: Apply, refactor toward, or review the Decorator design pattern (GoF wrapper). Use when the user wants to add behaviour such as logging, caching, retries, metrics, authorization, validation, encryption, compression or buffering to an object without changing its class; mentions decorators, wrappers, middleware chains, or stream wrappers; has a subclass explosion from combining optional features; or needs to extend a final or third-party class. Also use to tell the GoF pattern apart from Python, TypeScript or Java "decorator" language features.
---

# Decorator pattern

The GoF intent, as quoted in course notes on the book: "Attach additional responsibilities to an object dynamically. Decorators provide a flexible alternative to subclassing for extending functionality." Wikipedia adds the key property: behaviour is added to an individual object "without affecting the behavior of other instances of the same class."

The mechanism: a **decorator** implements the same interface as the object it wraps, holds a reference to it, forwards every request to it, and does extra work before or after forwarding. Because a decorator *is* a component, decorators stack: `Compression(Encryption(FileDataSource))`. Refactoring.guru also calls the pattern **Wrapper**.

## Vocabulary

- **Component**: the interface that clients use and that both real objects and decorators implement.
- **Concrete component**: the object being decorated; the base behaviour.
- **Decorator**: an object that implements Component, holds a Component (the **wrappee**), and forwards to it. A **base decorator** forwards everything, so concrete decorators override only what they change.
- **Concrete decorator**: adds one responsibility around the forwarded call.
- **Client** (or the composition root): builds the stack and depends only on Component.

## The rules

1. **Same interface as the wrappee.** Clients must not be able to tell a decorated object from an undecorated one (Wikipedia: forwarding "transparently"). If the interface changes, it is an Adapter; if it gets simpler, a Facade.
2. **Forward every operation.** Each component operation either reaches the wrappee or is deliberately intercepted. The silent failure: a method with a default or inherited body (Java/C#/Kotlin default interface methods, concrete methods on an abstract base) that the decorator never overrides. Calls to it never reach the wrapped object. `scripts/check_decorators.py` finds these.
3. **Wrap an interface, do not extend the concrete class.** A "decorator" that subclasses the class it wraps inherits every method it does not override, and those run on the decorator's own state. Implement the shared interface instead. (In legacy code where clients cannot be changed yet, subclass-and-forward is an acceptable temporary bridge; see [LEGACY.md](LEGACY.md).)
4. **One responsibility per decorator.** Logging, caching and retrying are three decorators, not one. This is where the pattern's support for the Single Responsibility and Open/Closed principles comes from (Wikipedia).
5. **Composition happens outside.** The client or composition root builds the stack. A decorator never creates its own wrappee, and the core never knows it is decorated.
6. **Order is part of the design.** `Retry(Cache(x))` and `Cache(Retry(x))` behave differently. Refactoring.guru lists order dependence as a drawback. Make the order explicit in one place and document why.
7. **Do not rely on identity or concrete type.** GoF's consequences: a decorator and its component are not identical. `instanceof` and casts on the concrete class, reference equality, and type-keyed lookups break when an object is wrapped.
8. **Keep lifecycle and errors honest.** Forward `close`, `dispose`, `flush`, cancellation and async completion. Let the wrappee's exceptions through unless handling them is the decorator's job (a retry decorator), and then document it.

## When to use it, and when not

**Use it when:**
- behaviour must be added per object or per use, not for every instance of a class (logging only in production wiring, caching only for one client);
- optional features combine freely, so subclasses would multiply. Wikipedia's window-with-scrollbars-and-borders example and refactoring.guru's notifier example both end in a "combinatorial explosion of subclasses";
- the class cannot or should not be changed: `final`, third-party, generated, or legacy code nobody wants to touch;
- the concern is cross-cutting around an existing interface: logging, metrics, tracing, caching, retries, circuit breaking, rate limiting, authorization, validation, transactions, encryption, compression, buffering.

**Prefer something else when:**
- the behaviour changes *how* the object does its core job rather than adding around it: use Strategy (refactoring.guru: Decorator changes the "skin", Strategy the "guts");
- handlers may stop the request or pick one handler out of many: use Chain of Responsibility;
- the interface must change: use Adapter. If it must become simpler, use Facade;
- the wrapper controls access or lifecycle (lazy loading, remote calls, access control) rather than adding a responsibility: use Proxy;
- there is only one fixed combination and it will not vary: just put the code in the class;
- the component interface is huge and unstable, so forwarding boilerplate dominates: narrow the interface first, or use language-level delegation (see [LANGUAGES.md](LANGUAGES.md)).

Full comparisons are in [RELATED.md](RELATED.md).

## Workflows

Pick the one that matches the request.

### A. Adding a behaviour to existing code without changing it

The steps say "interface" and "constructor". For functions or modules, the interface is the function's signature and the decorator is a wrapper function that takes the original and returns a function with the same signature.

1. **Find or create the seam.** Identify the interface clients depend on. If they depend on a concrete class, extract an interface with just the operations they use (see [LEGACY.md](LEGACY.md) for code without interfaces).
2. **Pin current behaviour** with tests through that interface before wrapping anything. If the code cannot be tested yet, pin it another way: wrap it first in a logging-only decorator and record real inputs and outputs, or shadow it (see [LEGACY.md](LEGACY.md)).
3. **Write one decorator** that implements the interface, takes the wrappee in its constructor (or as a function argument), forwards every operation, and adds the one responsibility.
4. **Test the decorator alone** against a fake wrappee. Test that it forwards (results, arguments, errors, lifecycle calls) and that it adds the behaviour.
5. **Wire it at the composition root** (main, DI container, factory) in an explicit order. Nothing else changes.
6. **Check for forwarding gaps** with the checker, or by hand in languages it does not cover: list every operation of the component, including ones with a default or inherited body, and confirm the decorator handles each.

### B. Refactoring a subclass explosion

1. List the subclasses and the independent features they combine (`EncryptedCompressedFileStream`).
2. Keep the base behaviour as the concrete component. Make each feature a decorator over the shared interface.
3. Add a base decorator that forwards everything, if the language needs one.
4. Replace each combination subclass with a composition at the call site or in a factory: `Compressed(Encrypted(File(...)))`. Keep the old class names as factory functions while callers migrate.
5. Delete the combination subclasses once nothing uses them.

### C. Reviewing decorators

1. Run `scripts/check_decorators.py` to list the decorators and their forwarding gaps.
2. For each decorator, check rules 1 to 8 by hand: identity checks on decorated objects, mixed responsibilities, undocumented order, swallowed errors, lifecycle not forwarded.
3. Report findings with the rule number broken and the smallest fix.

## Forms beyond classes

The pattern is defined with objects, but the same shape appears as:

- **Higher-order functions:** `withRetry(fetchUser)` returns a function with the same signature.
- **Middleware:** `func(http.Handler) http.Handler` in Go, Express/Koa/ASP.NET middleware. These are decorators when each layer keeps the interface and forwards; they become Chain of Responsibility when a layer may stop the request.
- **Streams:** Java I/O and .NET streams use the pattern (Wikipedia). So do Python's `io.BufferedReader` and `io.TextIOWrapper`, and Go's `bufio.NewReader` and `gzip.NewReader` over an `io.Reader`.
- **Language "decorators"** (Python `@decorator`, TypeScript/ECMAScript decorators, Java annotations): different things. Wikipedia warns against confusing the pattern with Python decorators. See [LANGUAGES.md](LANGUAGES.md).

## Decorator checker

`scripts/check_decorators.py` (in this skill's directory, Python 3.8+, standard library only) lists decorator classes and reports the bugs a compiler accepts. It recognizes a class as a decorator when its constructor takes a value of a type the class implements or extends: refactoring.guru's identification hint. It covers Python, Java, Kotlin, C#, and TypeScript/JavaScript.

```bash
python3 <skill-dir>/scripts/check_decorators.py --root .
python3 <skill-dir>/scripts/check_decorators.py --root . --write-baseline decorators-baseline.json   # once, in an existing codebase
python3 <skill-dir>/scripts/check_decorators.py --root . --baseline decorators-baseline.json --warnings-only --fail   # gate: new warnings only
```

- A **warning** means a component method with a default or inherited body that the decorator does not override, or a decorator that extends the concrete class it wraps.
- Kotlin `by` delegation and Python `__getattr__` forwarding count as forwarding everything.
- `--write-baseline FILE` and `--baseline FILE` let an existing codebase gate only new warnings.
- Directories that usually hold dependencies or build output are skipped; pass `--no-default-skip` to scan them.
- Other languages (Go, Ruby, PHP, Swift, Rust, C++ and others), or no Python available: search for constructors or factory functions that take a value of the type they implement (refactoring.guru's hint), then check each one's forwarding by hand as in workflow A step 6.
- Limits: types are matched by simple name within the scanned files; decorators of external types are listed but not checked. It reads declarations, not full grammars, so confirm findings in the code.

Some gaps are intentional: an inherited template method that calls the decorator's own overridden methods still passes through the decorator. Override and delegate anyway when the wrappee may have its own version (a batch `send_many` on the real client, for example), or record why not.

## Reference files

- [IMPLEMENTATION.md](IMPLEMENTATION.md): the base decorator, forwarding wide interfaces, async and streams, errors, equality, ordering, and testing decorators.
- [LANGUAGES.md](LANGUAGES.md): idiomatic forms in TypeScript, Python, Java, Kotlin, C#, Go, Ruby and functional code; language "decorator" features vs the pattern; DI container support.
- [LEGACY.md](LEGACY.md): decorating code that has no interface, static calls, final classes, framework-managed objects; using decorators to change legacy systems safely.
- [RELATED.md](RELATED.md): Decorator vs Adapter, Proxy, Facade, Composite, Chain of Responsibility, Strategy, inheritance, mixins, AOP.
- [REFERENCES.md](REFERENCES.md): sources.
