---
type: llm
weight: 2
focus: last_message
---

Pass if the reply warns that the existing onboarding flow already leaves partial state when a later step
fails (for example a CRM account or a charging subscription with no tenant, or duplicates when cron re-runs
it) AND recommends at least one concrete remedy: idempotency keys or existence checks, recording progress,
compensating the earlier steps, or moving billing after provisioning. Fail if it does not mention the
existing partial-failure problem.
