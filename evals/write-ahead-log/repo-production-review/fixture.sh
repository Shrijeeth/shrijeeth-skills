#!/usr/bin/env bash
# Copy the sample repo into the empty workspace and commit it, so the agent sees a normal git checkout.
set -euo pipefail
cp -R "$(cd "$(dirname "$0")" && pwd)/repo/." .
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "initial import"
