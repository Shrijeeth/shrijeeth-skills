# shrijeeth-skills

Agent skills for software design and engineering. Each skill is small and does one job. They work with Claude Code, Codex, Copilot, Gemini CLI, Cursor, and any agent that reads [Agent Skills](https://agentskills.io) `SKILL.md` files.

## Installation

The plugin route updates itself. The `npx skills` route copies editable files into your project, and you update them by hand. Pick one per agent, because installing both gives you every skill twice.

<details>
<summary><strong>Claude Code</strong></summary>

```bash
/plugin install shrijeeth-skills --marketplace Shrijeeth/shrijeeth-skills
```

On older Claude Code versions, add the marketplace first:

```bash
claude plugin marketplace add Shrijeeth/shrijeeth-skills
claude plugin install shrijeeth-skills@shrijeeth
```

</details>

<details>
<summary><strong>Codex</strong></summary>

```bash
codex plugin marketplace add Shrijeeth/shrijeeth-skills
codex plugin add shrijeeth-skills@shrijeeth
```

</details>

<details>
<summary><strong>GitHub Copilot</strong> (CLI and VS Code)</summary>

```bash
copilot plugin marketplace add Shrijeeth/shrijeeth-skills
copilot plugin install shrijeeth-skills@shrijeeth
```

In VS Code, run **Chat: Install Plugin From Source** and enter `https://github.com/Shrijeeth/shrijeeth-skills`.

</details>

<details>
<summary><strong>Gemini CLI</strong> (manual updates)</summary>

```bash
gemini skills install https://github.com/Shrijeeth/shrijeeth-skills.git --path skills/engineering
```

Re-run to update.

</details>

<details>
<summary><strong>Any other agent, or editable files</strong> (manual updates)</summary>

```bash
npx skills@latest add Shrijeeth/shrijeeth-skills -a <agent>  # cursor, opencode, windsurf, amp, ...; omit -a to choose
```

To update, run `npx skills@latest update`.

</details>

## Skills

### Engineering

#### Model-invoked

The agent reaches for these when the conversation calls for them. You can also call them by name.

- **[hexagonal-architecture](./skills/engineering/hexagonal-architecture/SKILL.md)**: Design, refactor, or review code with Alistair Cockburn's Hexagonal Architecture (Ports and Adapters). Works for new and legacy systems in any language. Covers the vocabulary and rules, incremental adoption in existing codebases, port design, the four-stage test sequence, common misconceptions, and worked TypeScript and Python examples. Includes [`check_hexagon.py`](./skills/engineering/hexagonal-architecture/scripts/check_hexagon.py), which fails when the app imports its adapters or infrastructure packages (Python, JS/TS, Go, JVM, C#), with a baseline mode so legacy codebases fail only on new violations.
- **[twelve-factor-app](./skills/engineering/twelve-factor-app/SKILL.md)**: Design, audit, or migrate a service with the Twelve-Factor App methodology, for new and legacy apps on any platform. Covers each factor's principles (12factor.net plus the 2024 to 2025 open-source revision), a migration order for legacy apps, a mapping to containers, Kubernetes, PaaS and serverless, and the open revision proposals (identity, telemetry, mounted secrets). Includes [`audit_12factor.py`](./skills/engineering/twelve-factor-app/scripts/audit_12factor.py), which reports likely violations by factor without printing secrets, with a baseline mode for legacy codebases.
- **[decorator-pattern](./skills/engineering/decorator-pattern/SKILL.md)**: Apply, refactor toward, or review the Decorator pattern (GoF wrapper) in any language, including legacy code without interfaces. Covers the rules (forward everything, wrap interfaces not concrete classes, one responsibility each, explicit order), comparisons with Adapter, Proxy, Facade, Composite, Chain of Responsibility, Strategy and AOP, and language idioms from Kotlin `by` to Go middleware. Includes [`check_decorators.py`](./skills/engineering/decorator-pattern/scripts/check_decorators.py), which lists decorators and finds the forwarding gaps compilers miss (Python, Java, Kotlin, C#, TS/JS).
- **[write-ahead-log](./skills/engineering/write-ahead-log/SKILL.md)**: Design, review, or retrofit crash safety with write-ahead logging and checkpointing, for new components and legacy code alike. Covers the rules (log first, durable before acknowledged, checksummed records, fatal fsync errors, directory fsync, atomic checkpoints, low-water marks), what storage really guarantees, PostgreSQL and SQLite checkpoint tuning, and checkpointing jobs, consumers and stream processors. Includes [`durability_lint.py`](./skills/engineering/write-ahead-log/scripts/durability_lint.py) for risky code and config, and [`reference_wal.py`](./skills/engineering/write-ahead-log/scripts/reference_wal.py), a small tested WAL with a crash-simulation self-test.
- **[saga-pattern](./skills/engineering/saga-pattern/SKILL.md)**: Design, review, or retrofit sagas, which keep data consistent across services with local transactions and compensations instead of distributed transactions, including existing multi-step processes that leave partial state behind. Covers compensable, pivot and retryable steps, idempotency, the transactional outbox, choreography vs orchestration, and isolation countermeasures. Includes [`saga_check.py`](./skills/engineering/saga-pattern/scripts/saga_check.py), which validates a saga spec and prints its failure matrix as a test plan, and [`reference_saga.py`](./skills/engineering/saga-pattern/scripts/reference_saga.py), a small orchestrator with a durable log and a crash-at-every-boundary self-test.

## Developing

```bash
npm install
npm run check-frontmatter   # every SKILL.md parses the way installers parse it
npm test                    # script tests
claude plugin validate .
scripts/link-skills.sh      # symlink skills into ~/.claude/skills and ~/.agents/skills
```

See [AGENTS.md](./AGENTS.md) for repo conventions (CLAUDE.md imports it).

## License

[MIT](./LICENSE)
