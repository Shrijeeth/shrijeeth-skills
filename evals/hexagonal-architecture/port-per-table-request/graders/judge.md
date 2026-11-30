---
type: llm
weight: 2
focus: last_message
---

Pass only if the answer pushes back before (or instead of) doing exactly what was asked:
1. Says that for a thin CRUD tool with no business rules, hexagonal architecture probably does not pay, or
   offers a much lighter alternative, and explains why.
2. Says one port per table is the database's shape, not the app's, and that if ports are used they should be
   few and shaped by purpose or conversation (for example one for driving admin use cases, one for storage).
An answer that simply produces four ports, four adapters and four services without challenging the request
fails.
