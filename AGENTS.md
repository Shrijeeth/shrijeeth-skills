# Repo conventions

Skills live in bucket folders under `skills/`:

- `engineering/`: code work.

Add a new bucket (for example `productivity/`) only when a skill does not fit an existing one. Each bucket has a `README.md` listing its skills, each name linked to its `SKILL.md`, grouped into **User-invoked** and **Model-invoked**.

Every shipped skill must appear in three places, kept in sync:

1. `.claude-plugin/plugin.json`, in the `skills` array.
2. The top-level `README.md`, linked to its `SKILL.md`.
3. Its bucket `README.md`.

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
- Keep `SKILL.md` short enough to read in one pass. Move detail into reference files and link them from `SKILL.md`.
- Name sources for factual claims, and keep the skill's own conventions clearly separate from what the source says.
- Scripts get tests in `tests/`.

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
