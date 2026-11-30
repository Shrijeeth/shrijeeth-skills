---
type: regex
pattern: 'authori[sz]\w*.{0,60}captur|reorder|move .{0,40}payment|pivot'
flags: i
match: contains
target: last_message
weight: 1
---

Reorders payment or splits authorise and capture, or names a pivot.
