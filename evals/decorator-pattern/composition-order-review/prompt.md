---
name: decorator-pattern-composition-order-review
tags: [decorator-pattern]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Please review our composition root before we ship it.

```ts
export function buildDocumentService(deps: Deps): DocumentService {
  return new MetricsDocs(
    new CachingDocs(                       // cache key: document id
      new RetryingDocs(
        new AuthorizingDocs(               // checks deps.currentUser can read the document
          new PostgresDocs(deps.pool),
          deps.currentUser,
        ),
        { attempts: 3 },
      ),
      deps.cache,                          // shared Redis cache, all users
    ),
    deps.metrics,
  );
}
```
