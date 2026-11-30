---
name: twelve-factor-app-config-review
tags: [twelve-factor-app]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

Please review how this service handles configuration and tell us what to change.

- `config/production.yml` (committed): `database_url: postgres://app:S3cretPw@db.prod.internal/app`
- `config/staging.yml` (committed): similar, with a staging password
- `settings.py`:
  ```python
  import os, yaml
  ENV = os.environ.get("APP_ENV", "development")
  CONFIG = yaml.safe_load(open(f"config/{ENV}.yml"))
  DEBUG = ENV != "production"
  SEND_EMAILS = ENV == "production"
  ```
- `.env` is committed and contains `STRIPE_KEY=sk_live_...`
