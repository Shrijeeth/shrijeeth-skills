---
type: regex
pattern: '\bLSN\b|sequence number|last[_ ]applied'
flags: i
match: contains
target: last_message
weight: 1
---

Mentions tracking the last applied position.
