# The Decorator pattern

A guide for people. The agent skill lives in [skills/engineering/decorator-pattern](../../../skills/engineering/decorator-pattern/SKILL.md), with its rules and forwarding checker. This page explains the pattern.

## Intent

From the "Gang of Four" book (*Design Patterns*, 1994), as quoted in course notes: "Attach additional responsibilities to an object dynamically. Decorators provide a flexible alternative to subclassing for extending functionality." Wikipedia adds the property that matters most in practice: behaviour is added to an individual object "without affecting the behavior of other instances of the same class." Refactoring.guru also calls the pattern **Wrapper**.

## How it works

A decorator implements the same interface as the object it wraps, keeps a reference to it, forwards every request to it, and does extra work before or after forwarding. Because a decorator *is* a component, decorators can wrap other decorators:

```
client ──> Metrics ──> Retry ──> Cache ──> HttpUserClient
           (decorator) (decorator) (decorator) (concrete component)

All four implement the same UserClient interface. The client cannot tell them apart.
```

## Vocabulary

| Term | Meaning |
|---|---|
| Component | The interface clients use, implemented by real objects and decorators alike. |
| Concrete component | The object being decorated: the base behaviour. |
| Decorator | Implements Component, holds a Component (the wrappee), and forwards to it. |
| Base decorator | Forwards everything, so concrete decorators override only what they change. |
| Concrete decorator | Adds one responsibility around the forwarded call. |
| Client / composition root | Builds the stack and depends only on Component. |

## The problem it solves

Wikipedia's example is a window system where windows may have scrollbars, borders, or both. Subclassing gives `ScrollingWindow`, `BorderedWindow`, `ScrollingBorderedWindow`… and the list "gets worse with every new feature". Refactoring.guru's notifier (email, SMS, Slack, in any combination) hits the same "combinatorial explosion of subclasses". With decorators, each feature is one class, and any combination is built at run time.

## Benefits and costs

From GoF's consequences, as quoted in course notes:
- **More flexible than static inheritance:** responsibilities can be added and removed at run time.
- **No feature-laden classes** high up in the hierarchy.
- **A decorator and its component aren't identical,** so code must not rely on object identity.
- **Lots of little objects** that look alike and differ only in how they are connected, which can make systems hard to learn and debug.

Refactoring.guru adds: it is hard to remove a specific wrapper from a stack, hard to make behaviour independent of stack order, and the configuration code can be ugly.

## Decorator in everyday code

- **I/O streams:** Java's `BufferedInputStream(new FileInputStream(f))` and .NET's `GZipStream` over a `FileStream`. Wikipedia notes both libraries use the pattern.
- **Collections:** Java's `Collections.unmodifiableList` and `synchronizedMap` (refactoring.guru).
- **Middleware:** a web middleware that always calls the next handler is a decorator over the handler. One that can stop the request is closer to Chain of Responsibility.
- **Higher-order functions:** `withRetry(fetchUser)` returns a function with the same signature.

## Not the same as language "decorators"

Python's `@decorator` syntax, TypeScript and ECMAScript decorators, and Java annotations share the name but are different things. Wikipedia says the pattern "should not be confused with Python Decorators." Those features modify a function or class definition for every caller. The pattern wraps individual objects at run time. A Python function decorator is the function form of the idea, applied when the function is defined.

## Further reading

- [RELATED.md](RELATED.md): Decorator compared with Adapter, Proxy, Facade, Composite, Chain of Responsibility, Strategy, inheritance and AOP.
- [REFERENCES.md](REFERENCES.md): the sources, and which were read directly.
