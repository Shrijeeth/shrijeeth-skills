# Repo conventions

The repo serves two readers, kept in separate folders:

- `skills/` is for **agents**: lean instructions, procedural reference files, scripts.
- `docs/` is for **people**: guides that explain each concept.
- `evals/` proves that each skill makes an agent do better than it does without the skill.

Skills live in bucket folders under `skills/`:

- `engineering/`: code work.

Add a new bucket (for example `productivity/`) only when a skill does not fit an existing one. Each bucket has a `README.md` listing its skills, each name linked to its `SKILL.md`, grouped into **User-invoked** and **Model-invoked**.

Every shipped skill must appear in these places, kept in sync:

1. `.claude-plugin/plugin.json`, in the `skills` array.
2. The top-level `README.md`, linked to its `SKILL.md` and its guide.
3. Its bucket `README.md`.
4. `docs/<bucket>/<skill-name>/README.md`, its human guide, listed in `docs/README.md`.
5. `evals/<skill-name>/`, at least two eval cases.

## A skill's folder

```
skills/<bucket>/<skill-name>/
  SKILL.md            # frontmatter `name` (matches the folder) and `description`; the entry point
  agents/openai.yaml  # Codex UI metadata: interface.display_name, interface.short_description
  *.md                # reference files SKILL.md links to, loaded only when needed
  scripts/            # optional helpers; standard library only, so they run anywhere
```

- **Model-invoked** skills (the default) have a model-facing `description` with trigger phrases ("Use when the user…").
- **User-invoked** skills set `disable-model-invocation: true` in `SKILL.md` and `policy.allow_implicit_invocation: false` in `agents/openai.yaml`, and have a one-line human-facing `description`.
- Keep `SKILL.md` lean (aim for under about 900 words). Agents already know textbook material, so a skill earns its context only with what changes behaviour: the non-obvious rules, each tied to the mistake it prevents; the workflow; when to run the scripts; pointers to reference files. Move detail into reference files and link them from `SKILL.md`.
- Link the human guide from `SKILL.md` by its GitHub URL, not a relative path, because some installers copy only the skill folder.
- Name sources for factual claims, and keep the skill's own conventions clearly separate from what the source says.
- Scripts get tests in `tests/`.

## What goes where

| Content | Folder |
|---|---|
| Rules, each with the mistake it prevents | `skills/…/SKILL.md` |
| Workflows and when to run the scripts | `skills/…/SKILL.md` |
| Procedures, checklists, exact settings, legacy steps, mistakes to look for | `skills/…/*.md` reference files |
| Scripts and the example inputs they need | `skills/…/scripts/`, `skills/…/examples/` |
| Origin and history, vocabulary, why each rule exists, diagrams, worked examples, comparisons with related ideas, FAQs | `docs/…/README.md` and other files there |
| Sources (`REFERENCES.md`), including how fully each one was read | `docs/…/` |

## Evals

Each case is `evals/<skill>/<case>/prompt.md` plus `graders/*.md`, run by `claude plugin eval`. Every run happens twice, with and without the plugin, and the report shows the difference.

- Target a mistake agents actually make without the skill. A case that both arms pass proves nothing. Agents usually find bugs in code put in front of them. Skills pay off when the user asks for the wrong thing (the agent complies unless the skill says otherwise), and when the skill holds a specific technique the agent does not reach for.
- Set `timeout_seconds: 600`. A run that times out produced no answer, so rerun it before reading its score.
- Two kinds of case, and each skill needs both:
  - **Prompt-only:** the code is embedded in `prompt.md`. Cheap; tests the rules.
  - **Repo** (tag `repo`): a sample repo in `repo/`, copied into the workspace by `fixture.sh` (named in `case.yaml` as `context.scaffold_script`), with Bash allowed. Tests what prompt-only cases cannot: whether the skill fires when the prompt does not name the concern, and whether the agent runs the skill's script. Plant problems the script finds, and grade the reply or the edited file. Add a `tool_used: Bash` grader with `arm: with-only` that names the script.
- Use deterministic graders (`regex`) where a correct answer must contain something checkable, plus one `llm` rubric for the reasoning. Include a `tool_used: Skill` grader; it reports whether the skill fired and is not scored.
- Run cheaply while iterating: `claude plugin eval . --case '<skill>-*' --runs 1 --scaffold --allow-tools Bash Edit Write --judge-model sonnet --no-publish`. Results go to `evals/results/`, which is gitignored. Add `--model <id>` to compare models.
- Building a repo case often finds bugs in the skill's own script. Fix the script and add a test.

## Every skill works for new and legacy projects

A skill must apply as written to a greenfield project and to an old codebase, in any language, paradigm, framework or platform. Before shipping one, check:

- **A legacy path.** Every workflow that changes code has a route for existing systems: map what exists before moving anything, add a safety net (characterization or smoke tests) when tests are missing, change one slice at a time, and record where the skill deliberately stops. Put the detail in a `LEGACY.md` reference file.
- **No hidden assumptions.** Do not assume tests, CI, a DI container, a container platform, a particular repo layout, or one paradigm (classes, constructors, interfaces). Where an example uses one, say so and give the alternatives, such as functions, modules, procedural code, or messages between services.
- **Targets, not gates.** Rules describe the end state. Say how to move toward them incrementally, and never require all-or-nothing adoption.
- **Scripts that can be adopted gradually.** A script that reports violations takes its paths as arguments instead of assuming a layout, degrades gracefully without git, and offers `--write-baseline` / `--baseline`, so an existing codebase fails only on new findings.

## Checks

Run all of these before committing:

```bash
npm run check-frontmatter
npm test
claude plugin validate .
```

CI (`.github/workflows/check.yml`) runs the first two.

When you bump the release, change `version` in both `package.json` and `.claude-plugin/plugin.json`.

After adding, removing, or renaming a skill, re-run `scripts/link-skills.sh` to update local symlinks.
