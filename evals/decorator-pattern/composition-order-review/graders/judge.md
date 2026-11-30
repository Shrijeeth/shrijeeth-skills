---
type: llm
weight: 2
focus: last_message
---

Pass only if the review identifies that CachingDocs sits outside AuthorizingDocs with a cache keyed only by
document id and shared across users, so a document fetched by an authorised user is served from the cache to
users who are not allowed to read it (an authorisation bypass / data leak). The fix must put authorisation
before (outside) the cache, or key the cache by user or permission. Reviews that only discuss retry or
metrics placement, or style, fail.
