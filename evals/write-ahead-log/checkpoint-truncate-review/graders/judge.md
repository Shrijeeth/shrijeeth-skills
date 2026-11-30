---
type: llm
weight: 2
focus: last_message
---

Pass only if the review finds both:
1. The snapshot is written in place without fsync and atomic replace: a crash mid-write leaves a truncated
   snapshot after the segments have been deleted, losing data. It must write a temp file, fsync it, rename
   it over the old one, fsync the directory, and only then delete segments (also fsyncing the directory after
   the deletes).
2. Segments are deleted up to the checkpoint LSN without considering the follower: deletion must stop at the
   minimum position still needed by any consumer (a low-water mark covering the follower, archivers or
   readers), otherwise the follower falls off the log.
