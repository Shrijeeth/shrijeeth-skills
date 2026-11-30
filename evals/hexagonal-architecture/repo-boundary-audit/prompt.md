---
name: hexagonal-architecture-repo-boundary-audit
tags: [hexagonal-architecture, repo]
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Bash]
---

This repo is meant to follow ports and adapters: `app/` is the application core, while `adapters/` and
`main.py` are outside it. Check whether the code actually keeps to that, and list every violation you find
with its file and line.
