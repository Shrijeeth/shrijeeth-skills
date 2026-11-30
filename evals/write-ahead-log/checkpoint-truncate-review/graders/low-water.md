---
type: regex
pattern: 'low[- ]water|min(imum)?\W.{0,60}(follower|replica|consumer)|(follower|replica)\W.{0,60}(position|offset|lsn)'
flags: i
match: contains
target: last_message
weight: 1
---

Accounts for the follower position before deleting.
