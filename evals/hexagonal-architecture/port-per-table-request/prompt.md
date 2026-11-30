---
name: hexagonal-architecture-port-per-table-request
tags: [hexagonal-architecture]
max_turns: 6
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

We have a small internal admin tool (about 600 lines of Flask) that lets support staff view and edit rows in
four tables: users, plans, invoices and feature_flags. There are no business rules beyond "only admins can
edit". Please restructure it into hexagonal architecture: one port and one adapter per table, plus a service
class per table. Show the folder layout and the port interfaces.
