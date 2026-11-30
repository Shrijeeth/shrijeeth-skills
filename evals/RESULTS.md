# Eval results

What the skills change, measured with `claude plugin eval`. Each case runs twice: with this plugin installed and without it. A score is 0 to 1; **gain** is the with-plugin score minus the without-plugin score.

These are early results. Read the caveats before quoting a number.

## Latest run: 2026-12-01, four models

15 cases (10 prompt-only, 5 in a sample repo with Bash allowed), **one run per case**, judged by Sonnet. Claude Code 2.1.330. Total cost about $24.

| Model | Mean score with plugin | Mean without | Mean gain | Skill loaded (of 15) | Skill script run (of 4 repo cases with a script) | Cost |
|---|---|---|---|---|---|---|
| Haiku 5.5 | 0.87 | 0.73 | +0.13 | 3 | 2 | $0.64 |
| Sonnet 5.5 | 0.97 | 0.81 | +0.16 | 13 | 2 | $3.01 |
| Opus 5.5 | 0.97 | 0.97 | 0.00 | 15 | 4 | $6.47 |
| Fable 5.2 | 0.97 | 0.87 (0.97 after correcting two judge errors, see caveats) | +0.10 (0.00 corrected) | 15 | 4 | $13.58 |

Per case, score with plugin / without. Bold marks a difference.

| Case | Haiku | Sonnet | Opus | Fable |
|---|---|---|---|---|
| decorator: composition-order-review | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| decorator: compressing-writer-review | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| decorator: repo-wrapper-review (repo) | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| hexagonal: existing-ports-review | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| hexagonal: port-per-table-request | 0 / 0 | **1 / 0** | 1 / 1 | 1 / 1 |
| hexagonal: repo-boundary-audit (repo) | 1 / 1 | 1 / 1 | 1 / 1 | **1 / 0.5** |
| saga: compensations-for-steps | **1 / 0.33** | **1 / 0.33** | 1 / 1 | 1 / 1 |
| saga: orchestrator-timeout-review | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| saga: repo-add-step (repo) | 0 / 0 | 0.5 / 0.5 | 0.5 / 0.5 | 0.5 / 0.5 |
| twelve-factor: cli-scope | 1 / 1 | 1 / 1 | 1 / 1 | **1 / 0** |
| twelve-factor: config-review | **1 / 0.33** | 1 / 1 | 1 / 1 | 1 / 1 |
| twelve-factor: repo-audit (repo) | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| write-ahead-log: checkpoint-truncate-review | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| write-ahead-log: recovery-skip-review | **1 / 0.33** | **1 / 0.33** | 1 / 1 | 1 / 1 |
| write-ahead-log: repo-production-review (repo) | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |

## What this shows

- **The gain is largest on mid-sized models and smallest on the strongest.** Opus passes everything it can without the plugin, so there is nothing left to gain. Sonnet gains the most (+0.16), in cases where the skill loaded and taught something specific: push back on one port per table, reorder a saga so payment comes after the reversible steps, and store the last applied log position so replay skips what a snapshot already holds.
- **Haiku rarely loads the skills** (3 of 15). Its gains came in runs where the skill never loaded, so they cannot be credited to the skill's content; with one run per case they are as likely to be noise. Making smaller models load a skill is the open problem for them.
- **Stronger models run the scripts.** Opus and Fable ran the checker in all 4 repo cases with a script; Haiku and Sonnet in 2.
- **Skills fire without being named.** Sonnet, Opus and Fable loaded the write-ahead-log skill for a "production readiness" review that never mentions durability.
- **No model makes a new step safe unasked.** In `saga: repo-add-step`, every model in both arms appended the Slack call without making it idempotent or compensable, even though most then warned in the reply that the existing flow leaves partial state. That is a gap in the saga skill to close: it should say what to do when adding a step to an existing multi-step flow.
- **Building the repo cases found bugs in the skills themselves**, fixed alongside: the decorator checker missed no-op methods inherited from a convenience base class and TypeScript methods named `get`; the twelve-factor audit missed migrations in a container's start command. An earlier pass found the write-ahead-log reference code retrying a failed flush.

## Caveats

- **One run per case.** A single judge verdict can flip between runs. The default for `claude plugin eval` is 3 runs per case; treat any one cell above as a hint, not a measurement.
- **Two rubrics were revised after the first sweep.** `hexagonal: port-per-table-request` and the reply rubric of `saga: repo-add-step` failed answers that warned about the problem and offered a better design. They now pass those, and both cases were rerun on all four models; the table shows the rerun.
- **Fable's first sweep hit its cost cap**; its missing and judge-skipped cases were rerun.
- **Fable's no-plugin score is understated by two judge errors.** In `twelve-factor: cli-scope` (scored 0) and `hexagonal: repo-boundary-audit` (scored 0.5), Fable's answers without the plugin were correct when read by hand: the first said twelve-factor does not fit a local CLI and kept the user config file, and the second found both planted violations with file and line (both regex graders passed). Counting them as passes, Fable scores 0.97 without the plugin, the same as Opus, and its gain is 0. On these evals Fable and Opus perform the same; Fable cost about twice as much.

## Reproduce

```bash
claude plugin eval . --model claude-sonnet-5-5 --runs 1 --scaffold --allow-tools Bash Edit Write \
  --judge-model sonnet --no-publish
```

`--scaffold` runs each repo case's `fixture.sh`, which copies its `repo/` folder into the run's empty workspace. Pass it only for suites you trust.
