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

## How the repo is organised

| Folder | For | What is in it |
|---|---|---|
| [`skills/`](./skills/) | agents | Lean `SKILL.md` files: the rules that change behaviour, workflows, and when to run the scripts. Procedural reference files and the scripts themselves. |
| [`docs/`](./docs/README.md) | people | Guides that explain each concept: origin, vocabulary, why each rule exists, diagrams, examples, comparisons, and sources. |
| [`evals/`](./evals/) | maintainers | Eval cases that check each skill makes an agent do better than it does without the skill. Latest results: [evals/RESULTS.md](./evals/RESULTS.md). |

## Skills

### Engineering

All are model-invoked: the agent loads one when the conversation calls for it, and you can also call them by name. Each works for new and legacy codebases in any language.

| Skill | Guide for people | What the agent gets |
|---|---|---|
| [hexagonal-architecture](./skills/engineering/hexagonal-architecture/SKILL.md) | [Hexagonal Architecture](./docs/engineering/hexagonal-architecture/README.md) | Rules for ports and adapters, refactoring workflows for legacy code, and [`check_hexagon.py`](./skills/engineering/hexagonal-architecture/scripts/check_hexagon.py), which flags app code that imports adapters or infrastructure (Python, JS/TS, Go, JVM, C#). |
| [twelve-factor-app](./skills/engineering/twelve-factor-app/SKILL.md) | [Twelve-Factor App](./docs/engineering/twelve-factor-app/README.md) | A factor checklist, a legacy migration order, a platform mapping (VMs, Kubernetes, serverless, PaaS), and [`audit_12factor.py`](./skills/engineering/twelve-factor-app/scripts/audit_12factor.py), a repo audit by factor that never prints secrets. |
| [decorator-pattern](./skills/engineering/decorator-pattern/SKILL.md) | [Decorator pattern](./docs/engineering/decorator-pattern/README.md) | Wrapper rules, language idioms, legacy techniques, and [`check_decorators.py`](./skills/engineering/decorator-pattern/scripts/check_decorators.py), which finds forwarding gaps compilers miss. |
| [write-ahead-log](./skills/engineering/write-ahead-log/SKILL.md) | [Write-ahead logging and checkpointing](./docs/engineering/write-ahead-log/README.md) | Crash-safety rules, checkpoint tuning, [`durability_lint.py`](./skills/engineering/write-ahead-log/scripts/durability_lint.py) for risky code and config, and [`reference_wal.py`](./skills/engineering/write-ahead-log/scripts/reference_wal.py), a crash-tested reference log. |
| [saga-pattern](./skills/engineering/saga-pattern/SKILL.md) | [Saga pattern](./docs/engineering/saga-pattern/README.md) | Step-ordering, idempotency and compensation rules, [`saga_check.py`](./skills/engineering/saga-pattern/scripts/saga_check.py), which prints a failure-matrix test plan, and [`reference_saga.py`](./skills/engineering/saga-pattern/scripts/reference_saga.py), a crash-tested orchestrator. |

The scripts need Python 3.8+ and nothing else. Every script that reports violations has a baseline mode, so an existing codebase fails only on new findings.

## Developing

```bash
npm install
npm run check-frontmatter   # every SKILL.md parses the way installers parse it
npm test                    # script tests
claude plugin validate .
scripts/link-skills.sh      # symlink skills into ~/.claude/skills and ~/.agents/skills

# Evals: each case runs with and without the plugin and reports the difference.
# one skill, one run per case (repo cases need --scaffold and Bash)
claude plugin eval . --case 'write-ahead-log-*' --runs 1 --scaffold --allow-tools Bash Edit Write --judge-model sonnet --no-publish
# full suite on one model (3 runs per case)
claude plugin eval . --model claude-sonnet-5-5 --scaffold --allow-tools Bash Edit Write --judge-model sonnet --no-publish
```

See [AGENTS.md](./AGENTS.md) for repo conventions (CLAUDE.md imports it).

## License

[MIT](./LICENSE)
