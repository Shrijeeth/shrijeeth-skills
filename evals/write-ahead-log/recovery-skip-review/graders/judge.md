---
type: llm
weight: 2
focus: last_message
---

Pass only if the review finds both:
1. Skipping a corrupt record and continuing is wrong. Only an incomplete or bad record at the tail (a torn
   final write, never acknowledged) may be truncated; a bad record followed by valid ones means
   acknowledged data is lost and recovery must stop and report it, not silently continue. (It may also note
   that after a bad length the reader is misaligned.)
2. Replaying the whole log over a snapshot re-applies records the snapshot already contains; replay must be
   idempotent, for example by storing the last applied LSN/sequence number with the snapshot and skipping
   records at or below it.
