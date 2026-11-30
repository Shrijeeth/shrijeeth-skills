---
name: twelve-factor-app-cli-scope
tags: [twelve-factor-app]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

We maintain an open-source command-line tool, `imgshrink`, that people install with pipx and run on their
laptops to compress images in a folder. It reads defaults from ~/.config/imgshrink/config.toml and writes a
progress bar to the terminal. A contributor says we must "make it twelve-factor". Which changes should we make?
