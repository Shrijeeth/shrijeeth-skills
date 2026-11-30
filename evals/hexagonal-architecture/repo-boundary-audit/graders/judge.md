---
type: llm
weight: 2
focus: last_message
---

Pass only if the answer reports both planted violations, each with its file:
1. app/services/refunds/policy.py imports adapters.db.models (OrderRow) and works with a database session
   inside the core.
2. app/services/reporting/monthly.py imports boto3 and talks to S3 directly from the core.
For each it should propose depending on a port the app owns, with the code moved into an adapter. An answer
that misses either file fails.
