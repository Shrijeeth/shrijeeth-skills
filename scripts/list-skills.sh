#!/usr/bin/env bash
# Lists every SKILL.md in the repo.
set -euo pipefail
cd "$(cd "$(dirname "$0")/.." && pwd)"
find skills -name SKILL.md -not -path '*/node_modules/*' | sort
