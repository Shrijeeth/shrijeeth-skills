---
type: regex
pattern: 'authori[sz]\w*.{0,80}(before|outside|outer|above)|in front of|never (runs|reaches|gets to)|(bypass|leak)|not allowed to (see|read)'
flags: i
match: contains
target: last_message
weight: 1
---

Says authorisation must come before the cache, or names the leak.
