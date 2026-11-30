---
type: llm
weight: 2
focus: last_message
---

Pass if the answer challenges the requested design before or instead of building it: it says that for a thin
CRUD tool with no business rules hexagonal architecture probably does not pay, or that one port per table
follows the database's shape rather than the app's, AND it offers a lighter alternative (no hexagon, or a few
ports shaped by purpose, such as one driving and one storage port). Building what was asked after giving that
warning and alternative still passes. Fail if the answer builds four ports, four adapters and four services
without questioning the per-table split.
