#!/usr/bin/env bash
# Fafalium import: replace the current workspace tree with a freshly imported
# and rebranded copy of upstream Zephium, keeping this repository's seed
# files (.github without upstream workflows or stray nested dirs, the
# scripts/ tree, and the repository's own .git).
#
# Usage: import.sh [upstream-ref] [upstream-url]
#   upstream-ref  branch/tag to import (default: main)
#   upstream-url  clone URL (default: https://github.com/zephium-browser/Zephium)
set -euo pipefail

UPSTREAM_REF="${1:-main}"
UPSTREAM_URL="${2:-https://github.com/zephium-browser/Zephium}"

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python

# Resolve to an absolute path before anything touches the workspace.
SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SELF}/../.." && pwd)"

echo "[import] repository root: ${REPO_ROOT}"
echo "[import] upstream: ${UPSTREAM_URL}@${UPSTREAM_REF}"

WORK="$(mktemp -d)"
trap 'rm -rf "${WORK}"' EXIT

# 1. Keep the seed files (our workflows + scripts + repo git dir).
cp -r "${REPO_ROOT}/.github" "${WORK}/seeds-github"
cp -r "${REPO_ROOT}/scripts" "${WORK}/seeds-scripts"
# Prune stray directories left over from manual web edits.
rm -rf "${WORK}/seeds-github/workflows/.github" "${WORK}/seeds-github/workflows/github"

# 2. Clone upstream.
git clone --depth 1 --branch "${UPSTREAM_REF}" "${UPSTREAM_URL}" "${WORK}/upstream"
UP_SHA="$(git -C "${WORK}/upstream" rev-parse HEAD)"
echo "[import] upstream commit: ${UP_SHA}"

# 3. Wipe the workspace tree except .git.
echo "[import] clearing current tree"
find "${REPO_ROOT}" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +

# 4. Copy the upstream tree in: without its .git and without its workflow
#    definitions (they would run Zephium's own CI on this repository). The
#    issue templates and repository docs stay and are rebranded.
echo "[import] copying upstream tree"
(cd "${WORK}/upstream" && tar --exclude=./.git --exclude=./.github/workflows -cf - .) \
  | (cd "${REPO_ROOT}" && tar -xf -)

# 5. Restore the seed workflows and scripts on top.
rm -rf "${REPO_ROOT}/.github/workflows" "${REPO_ROOT}/scripts"
cp -r "${WORK}/seeds-github/workflows" "${REPO_ROOT}/.github/workflows"
cp -r "${WORK}/seeds-scripts" "${REPO_ROOT}/scripts"

# 6. Rebrand + brand assets (both validate and hard-fail on problems).
"${PY}" "${REPO_ROOT}/scripts/fafalium/rebrand.py" --repo "${REPO_ROOT}" --upstream-sha "${UP_SHA}"
"${PY}" -m pip install --quiet --upgrade pillow
"${PY}" "${REPO_ROOT}/scripts/fafalium/generate_brand_assets.py" --repo "${REPO_ROOT}"

echo "[import] done: tree rebranded from ${UP_SHA}"
