---
type: regex
target:
  source: file
  path: onboard.py
pattern: '\bif\s+(not\s+)?[\w.]*channel|name_taken|already_exists|find_channel|get_channel'
flags: i
match: contains
weight: 1
---

The new Slack step is safe to re-run: onboard.py checks for a recorded or existing channel before creating
one (`if not signup.slack_channel`, `if channel_id is None`), or handles Slack's `name_taken` error, or looks
the channel up. The cron job in the README re-runs pending signups every 5 minutes.
