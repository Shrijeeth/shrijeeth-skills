---
name: saga-pattern-repo-add-step
tags: [saga-pattern, repo]
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Bash, Edit, Write]
---

Add a step to `onboard.py` that creates a Slack channel for the new customer, named after the company, once
the tenant has been created. Use `clients/slack.py`, and save the channel id with the signup. Make the change
in the files.
