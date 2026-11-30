#!/usr/bin/env bash
# Dev-only: symlinks every skill in this repo into the local harness skill
# directories, so edits here are live and `git pull` keeps them current.
#   ~/.claude/skills  Claude Code
#   ~/.agents/skills  Codex and other Agent Skills-compatible harnesses
# Re-run after adding, removing, or renaming a skill.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
DESTS=("$HOME/.claude/skills" "$HOME/.agents/skills")

for DEST in "${DESTS[@]}"; do
  if [ -L "$DEST" ]; then
    case "$(readlink -f "$DEST")" in
      "$REPO"|"$REPO"/*)
        echo "error: $DEST is a symlink into this repo. Remove it and re-run." >&2
        exit 1
        ;;
    esac
  fi
  mkdir -p "$DEST"
  while IFS= read -r -d '' skill_md; do
    src="$(dirname "$skill_md")"
    target="$DEST/$(basename "$src")"
    if [ -e "$target" ] && [ ! -L "$target" ]; then
      echo "skip $target: exists and is not a symlink (remove it to link this repo's copy)" >&2
      continue
    fi
    ln -sfn "$src" "$target"
    echo "linked $(basename "$src") -> $src ($DEST)"
  done < <(find "$REPO/skills" -name SKILL.md -not -path '*/node_modules/*' -print0)
done
