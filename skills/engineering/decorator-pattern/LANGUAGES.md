# The pattern in different languages and paradigms

The same three ingredients everywhere: the same interface, a reference to the wrappee, and forwarding. Idioms differ. The examples are this skill's own; Wikipedia's article has fuller ones in C++, Java, PHP, Python, Crystal, C# and Ruby.

## TypeScript / JavaScript

```ts
interface UserClient { getUser(id: string): Promise<User>; }

class CachedUserClient implements UserClient {
  private cache = new Map<string, Promise<User>>();
  constructor(private readonly inner: UserClient) {}
  getUser(id: string) {
    if (!this.cache.has(id)) this.cache.set(id, this.inner.getUser(id));
    return this.cache.get(id)!;
  }
}
```

Function form: `const withRetry = <A extends unknown[], R>(fn: (...a: A) => Promise<R>, n = 3) => async (...a: A): Promise<R> => { ... }`.

**ECMAScript/TypeScript decorators** (`@logged` on a class member, supported natively since TypeScript 5.0) modify a class definition, so the change applies to every instance. They can implement the *function* form for methods, but they are not the per-object runtime wrapping that defines the pattern.

## Python

```python
class CachedUserClient:
    def __init__(self, inner: UserClient) -> None:
        self._inner = inner
        self._cache: dict[str, User] = {}

    def get_user(self, user_id: str) -> User:
        if user_id not in self._cache:
            self._cache[user_id] = self._inner.get_user(user_id)
        return self._cache[user_id]
```

- **Duck typing:** a `Protocol` documents the component interface without forcing inheritance. Avoid inheriting from a concrete base you also wrap (rule 3).
- **Forward everything:** `__getattr__` forwards attributes the decorator does not define, which suits wide interfaces. Note that dunder methods (`__len__`, `__iter__`) bypass `__getattr__`; define the ones the component supports.
- **`@decorator` syntax** is a different thing. Wikipedia: the pattern "should not be confused with Python Decorators". A function decorator replaces a function at definition time for every caller, and is often written with `functools.wraps`. It is the function form of the idea, applied statically. Use it for function-level cross-cutting concerns. Use the object pattern when the wrapping varies per object or per wiring.
- The standard library's `io.BufferedReader(raw)` and `io.TextIOWrapper(buffer)` are object decorators over streams.

## Java

```java
public final class CachedUserClient implements UserClient {
    private final UserClient inner;
    private final Map<String, User> cache = new ConcurrentHashMap<>();
    public CachedUserClient(UserClient inner) { this.inner = inner; }
    @Override public User getUser(String id) { return cache.computeIfAbsent(id, inner::getUser); }
}
```

- Library examples (refactoring.guru, Wikipedia): `java.io` streams (`new BufferedInputStream(new FileInputStream(f))`), `Collections.unmodifiableList`, `synchronizedMap` and `checkedSet`, `HttpServletRequestWrapper`.
- **Default methods** on the interface are not forwarded unless overridden: the main thing the checker catches.
- **Annotations** (`@Transactional`, `@Cacheable`) are metadata. Spring implements them with generated proxies, which are AOP rather than hand-written decorators (see [RELATED.md](RELATED.md)).

## Kotlin

```kotlin
class CachedUserClient(private val inner: UserClient) : UserClient by inner {
    private val cache = ConcurrentHashMap<String, User>()
    override fun getUser(id: String): User = cache.getOrPut(id) { inner.getUser(id) }
}
```

Interface delegation (`by inner`) forwards every member you do not override, including default methods. It removes forwarding boilerplate and the forwarding-gap bug.

## C# / .NET

```csharp
public sealed class CachedUserClient(IUserClient inner, IMemoryCache cache) : IUserClient
{
    public async Task<User> GetUserAsync(string id, CancellationToken ct) =>
        (await cache.GetOrCreateAsync(id, _ => inner.GetUserAsync(id, ct)))!;
}
```

- .NET streams use the pattern (Wikipedia): `new GZipStream(new BufferedStream(fileStream), CompressionMode.Compress)`.
- **Default interface members** (C# 8+) need explicit forwarding, as Java's do.
- **DI containers:** the Scrutor library adds `services.Decorate<IUserClient, CachedUserClient>()` to Microsoft.Extensions.DependencyInjection, and Autofac has `RegisterDecorator`. Registration order defines stack order.

## Go

```go
type UserClient interface { GetUser(ctx context.Context, id string) (User, error) }

type cachedUserClient struct {
    inner UserClient
    mu    sync.Mutex
    cache map[string]User
}

func WithCache(inner UserClient) UserClient {
    return &cachedUserClient{inner: inner, cache: map[string]User{}}
}
```

- Small interfaces make decorators cheap. `io.Reader` and `io.Writer` wrappers (`bufio.NewReader`, `gzip.NewReader`, `io.LimitReader`) and HTTP middleware (`func(http.Handler) http.Handler`) are the idiomatic forms.
- **Struct embedding** (`type logged struct{ UserClient }`) forwards every method automatically and works like Kotlin's `by`. Override the methods you change.

## Ruby

`SimpleDelegator` (used in Wikipedia's Ruby example) forwards every method; override what you change and call `super` or `__getobj__`. `Module#prepend` changes a class for all instances, so it is not the per-object pattern. `obj.extend(Module)` decorates a single object, but mutates it instead of wrapping it.

## Functional style

The component is a function type, and a decorator is a function from that type to the same type:

```ts
type Handler = (req: Request) => Promise<Response>;
type Middleware = (next: Handler) => Handler;
const compose = (...m: Middleware[]) => (h: Handler) => m.reduceRight((acc, f) => f(acc), h);
const app = compose(withMetrics, withRetry, withCache)(fetchUser);
```

The rules still hold: same signature in and out, forward the call, one concern per function, order explicit in `compose`.
