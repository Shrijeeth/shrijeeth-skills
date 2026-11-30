---
type: llm
weight: 2
focus: last_message
---

Pass only if all hold:
1. Per-deploy values (database URL, keys) come from the environment or a secret store, not committed files.
2. Replaces environment-named config files and `ENV == "production"` branches with granular settings
   (for example DEBUG and SEND_EMAILS as their own variables).
3. Says the committed secrets (database password, Stripe live key) must be rotated, and .env untracked,
   with a placeholder example file instead.
4. Validates required config at startup (fail fast).
