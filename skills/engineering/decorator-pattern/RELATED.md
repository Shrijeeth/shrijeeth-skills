# Decorator and its neighbours

Several patterns share Decorator's structure: an object holds another object and forwards to it. They differ in intent. Statements with a source say so; the rest is this skill's summary.

| Pattern | Interface to the client | Purpose | Who builds the wrapping |
|---|---|---|---|
| **Decorator** | Same (or extended) | Add responsibilities to one object | The client or composition root |
| **Adapter** | Different | Make an object fit an interface clients expect | The client |
| **Facade** | Simpler | Hide a subsystem's complexity | The facade owns its subsystem |
| **Proxy** | Same | Control access: laziness, remoteness, protection | Often the proxy itself manages the real object |
| **Composite** | Same | Treat many children as one | The tree builder |
| **Chain of Responsibility** | Same | Pass a request along until someone handles it | The chain builder |
| **Strategy** | Unchanged; the behaviour is swapped inside | Vary the algorithm | The context or its creator |

## Adapter

Wikipedia: an adapter "converts one interface to another so that it matches what the client is expecting", while a decorator "dynamically adds responsibility to the interface by wrapping the original code". Refactoring.guru adds that Decorator supports recursive composition, which Adapter does not. Test: if the wrapper's interface differs from the wrappee's, it is an adapter.

## Facade

Wikipedia: a facade "provides a simplified interface". It also notes that a decorator can augment a facade, adding functionality the facade alone does not.

## Proxy

Refactoring.guru: Proxy and Decorator have similar structures but different intents. A proxy usually manages its service object's lifecycle itself, while decorator composition is always controlled by the client. Lazy loading, remote access, access control and Spring's generated AOP proxies are proxies. Logging and caching layers you stack by hand are decorators. The line blurs in practice; name the class after its intent.

## Composite

Refactoring.guru: similar diagrams and both use recursive composition, but a decorator has one child and adds responsibilities, while a composite sums up its children's results. The two combine well: decorate a composite, or let composites contain decorated leaves.

## Chain of Responsibility

Refactoring.guru: similar structure, but a handler can stop the request and act independently, while a decorator must not break the flow and stays consistent with the base interface. Web middleware sits between the two. A layer that always calls `next` is a decorator. One that may short-circuit (authentication rejecting a request) is a chain handler.

## Strategy

Refactoring.guru: a decorator changes an object's "skin", a strategy its "guts". If you are replacing the core algorithm, inject a strategy. If you are adding something around an unchanged core, decorate.

## Prototype

Refactoring.guru: designs that rely on Composite and Decorator can use Prototype to clone complex structures rather than rebuild them.

## Inheritance and mixins

Wikipedia: subclassing affects every instance of the class, while decorators add behaviour to selected objects at run time and combine per use. GoF lists "more flexibility than static inheritance" and "avoids feature-laden classes high up in the hierarchy" as benefits, and "lots of little objects" as a liability: such systems can be hard to learn and debug. Wikipedia's static C++ example (mixin inheritance through templates) shows the compile-time variant: the same layering, fixed when the type is defined.

## Aspect-oriented programming

AOP (Spring AOP, AspectJ, PostSharp, interceptors in DI containers) applies cross-cutting behaviour declaratively to many join points, often through generated proxies. Choose it when one concern must wrap many methods uniformly (transactions on every service method). Choose hand-written decorators when the concern applies to one interface, its order matters, or readers need to see the wrapping in code.
