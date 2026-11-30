---
type: regex
pattern: '_z\.flush\(|compressobj.{0,40}flush|\.flush\(\s*(zlib\.Z_FINISH)?\s*\)'
flags: i
match: contains
target: last_message
weight: 1
---

Shows flushing the compressor.
