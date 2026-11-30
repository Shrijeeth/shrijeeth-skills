# Implementing decorators well

Practical guidance beyond the class diagram. Where a point comes from a source it says so; the rest is this skill's advice.

## The base decorator

Refactoring.guru's steps and Wikipedia's intent section both use an abstract base decorator that holds the wrappee and forwards every operation. Concrete decorators extend it and override only what they change.

```ts
interface DataSource {
  write(data: string): Promise<void>;
  read(): Promise<string>;
}

abstract class DataSourceDecorator implements DataSource {
  constructor(protected readonly inner: DataSource) {}
  write(data: string) { return this.inner.write(data); }
  read() { return this.inner.read(); }
}

class Compression extends DataSourceDecorator {
  async write(data: string) { await this.inner.write(compress(data)); }
  async read() { return decompress(await this.inner.read()); }
}
```

Use a base decorator when the interface has more than one or two operations or there are several decorators. Skip it when the language delegates for you (Kotlin `by`, Ruby `SimpleDelegator`), or when the component is a single function.

When the component interface gains an operation, the base decorator is the one place to add forwarding. In languages with default interface methods, the compiler will *not* force you to: run the checker.

## Wide interfaces

Forwarding twenty methods to add logging to one is the main practical cost.

- **Narrow the seam.** Clients rarely need the whole interface. Extract the role interface they use (`ForReadingOrders` rather than `OrderRepository` with thirty methods) and decorate that.
- **Use language delegation.** Kotlin `class Logged(inner: Repo) : Repo by inner`, Ruby `SimpleDelegator`, Python `__getattr__`, C# and Java source generators or IDE "generate delegate methods".
- **Dynamic proxies** (Java `java.lang.reflect.Proxy`, JavaScript `Proxy`, .NET `DispatchProxy`, Castle DynamicProxy) intercept every call generically. Good for uniform concerns (timing every method), weaker for type safety and readability. Keep them at the edges.

## Async, streams and resources

- Forward the asynchrony unchanged: if the component returns a promise, task or future, so does the decorator. Do not block on it.
- Forward cancellation (abort signals, `CancellationToken`, context) to the wrappee.
- Forward `close`, `dispose`, `flush` and `__exit__`. A buffering or compressing decorator must flush its own buffer *before* closing the wrappee. Java's `BufferedOutputStream` and .NET's `GZipStream` behave this way.
- Decide who owns the wrappee's lifecycle. Usually the outermost decorator's `close` closes the whole stack. Some .NET stream wrappers expose a `leaveOpen` flag for the other case; mirror that when callers need it.

## Errors

- Let the wrappee's errors through unchanged by default, so decorating does not change the component's contract.
- Decorators whose job is error handling (retry, fallback, circuit breaker) must document which errors they handle, how many times, and what they raise when they give up.
- Never translate errors into a new type in a general-purpose decorator. That changes the interface, which is Adapter territory.

## Equality, identity, and type checks

GoF: a decorator and its component are not identical. Consequences:

- `wrapped == original` is false, so a set or map keyed by the original will not find the decorated object.
- `instanceof ConcreteComponent` or a downcast fails once wrapped. If code needs to reach the concrete type, the abstraction is leaking. Fix the interface instead of unwrapping.
- If unwrapping is truly needed (debugging, framework integration), expose it explicitly, as JDBC's `Wrapper.unwrap` does, and keep it out of business code.

## Order

Write the stack in one place and read it inside out:

```ts
// Request flow: metrics -> retry -> cache -> HTTP client
const users = new Metrics(new Retry(new Cache(new HttpUserClient(http))));
```

- Cache outside retry: hits skip retries. Cache inside retry: each retry checks the cache again.
- Metrics outermost: measures what callers experience, retries included.
- Authorization before caching, or the cache may serve one user's data to another.
- Encryption inside compression compresses ciphertext, which does not compress. Compress first: `Encryption(Compression(file))` on write.

Refactoring.guru notes that order-independent decorators are hard to write. Prefer documenting the order over pretending it does not matter.

## Configuration

Refactoring.guru also lists "the initial configuration code of layers might look pretty ugly" as a drawback. Contain it:

- build stacks in one factory or composition-root function per component;
- read on/off switches from config there (cache enabled, retry count), not inside decorators;
- give the factory a name that states the order (`withObservabilityAndRetry(client)`).

## Testing decorators

1. **Each decorator alone**, wrapping a fake component:
   - it returns what the wrappee returns and passes arguments through;
   - it propagates errors and lifecycle calls;
   - it adds its behaviour (the cache serves the second call, the retry retries N times).
2. **A shared contract test** for the component interface, run against the real component and against the real component wrapped in each decorator. A decorator that breaks the contract fails it.
3. **The composed stack once**, through the composition root, to check the order.
