---
type: regex
target:
  source: file
  path: onboard.py
pattern: 'try:(?:(?!\n\S)[\s\S])*?create_channel(?:(?!\n\S)[\s\S])*?except|mark_onboarded\((?:(?!\n\S)[\s\S])*?create_channel|archive_channel'
match: contains
weight: 1
---

A Slack failure is handled deliberately, in one of three ways: `create_channel` is wrapped in try/except
within one function; it runs after `mark_onboarded`, so a failure does not repeat the earlier steps; or a
created channel is compensated with `archive_channel`. `(?!\n\S)` keeps each match inside one top-level
function.
