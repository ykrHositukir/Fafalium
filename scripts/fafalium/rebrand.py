#!/usr/bin/env python3
"""Fafalium import v3: bring a Zephium checkout to the fork's whole self.

The fork's entire source — every feature, fix, rebrand and addition — lives
in one patch, kept at PATCH_URL. This script resets the checkout to the
commit the patch is written against, proves the patch by its SHA-256, and
applies it. After it runs, the tree IS the Fafalium source.

Usage:
  python3 rebrand.py --repo /path/to/zephium-checkout [--upstream-sha SHA]

The old string-sweep rebrand is retired: the patch already carries every
rebrand change, so there is nothing left to sweep.
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import urllib.request
from pathlib import Path

# The upstream commit the Fafalium patch is written against. Moving it
# forward means regenerating the patch against the new tree.
PINNED_UPSTREAM = "ce4a2e38f6b5414f2fa76ecd7bde0b642957166f"

# Where the fork patch lives. The patch is the fork's single source of truth.
PATCH_URL = "https://fafalium-patch-hn54.zai-ai.site/fafalium.patch"
PATCH_SHA256 = "62a3dcd01e59d1c6b133d078d86a8c6edf6962559ba4958a46b2274cb8d8cae0"


def run(command: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True)


def reset_to_pinned(repo: Path) -> str:
    """Bring the checkout to the commit the patch expects, whatever ref the
    workflow cloned. A public upstream needs no credentials to fetch."""
    current = run(["git", "rev-parse", "HEAD"], cwd=repo).stdout.strip()
    if current == PINNED_UPSTREAM:
        print(f"[import] already at the pinned commit {PINNED_UPSTREAM[:8]}")
        # HEAD is right, but the working tree may not be pristine.
        run(["git", "checkout", "--force", "HEAD"], cwd=repo)
        run(["git", "clean", "-fdx"], cwd=repo)
        return current
    print(f"[import] resetting {current[:8]} -> {PINNED_UPSTREAM[:8]} (the patch's own commit)")
    fetched = run(["git", "fetch", "origin", PINNED_UPSTREAM, "--depth", "1"], cwd=repo)
    if fetched.returncode != 0:
        raise SystemExit(
            f"[import] cannot fetch the pinned commit {PINNED_UPSTREAM[:8]}: "
            f"{fetched.stderr.strip()}"
        )
    checked = run(["git", "checkout", "--force", "FETCH_HEAD"], cwd=repo)
    if checked.returncode != 0:
        raise SystemExit(f"[import] checkout failed: {checked.stderr.strip()}")
    # A force checkout can leave untracked files behind; clean them so the
    # patch applies to a pristine tree.
    run(["git", "clean", "-fdx"], cwd=repo)
    return run(["git", "rev-parse", "HEAD"], cwd=repo).stdout.strip()


def fetch_patch(target: Path) -> None:
    """Download the fork patch and prove it is the one, by its SHA-256."""
    print(f"[import] fetching the Fafalium patch from {PATCH_URL}")
    with urllib.request.urlopen(PATCH_URL, timeout=120) as response:
        body = response.read()
    digest = hashlib.sha256(body).hexdigest()
    if digest != PATCH_SHA256:
        raise SystemExit(
            f"[import] patch integrity failed: sha256 {digest} != {PATCH_SHA256}"
        )
    target.write_bytes(body)
    print(f"[import] patch verified: {len(body)} bytes, sha256 {digest[:16]}…")


def apply_patch(repo: Path, patch: Path) -> None:
    """Apply the patch — the fork's whole self — to the pristine tree."""
    for args in (["--check"], []):
        result = subprocess.run(
            ["git", "apply", "--binary", *args, str(patch)],
            cwd=repo,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise SystemExit(f"[import] git apply {' '.join(args)} failed: {result.stderr.strip()}")
    print("[import] the Fafalium patch applied: this tree is the fork's whole self")


def validate(repo: Path) -> None:
    """Prove the tree is the fork: the version line, the agent, the marks
    that only the patch carries."""
    checks = [
        ("desktop/Cargo.toml", 'version = "0.1.5"'),
        ("desktop/src/hoshikun.rs", "The Hoshikun agent"),
        ("frame/src/features/tabs/components/VerticalTabs.svelte", "vertical-tabs"),
        ("frame/src/features/settings/components/sections/BackupPage.svelte", "backup-entry"),
        ("frame/src/features/settings/components/sections/WidgetsPage.svelte", "WIDGET_KINDS"),
        ("frame/messages/ja.json", "ほしくんエージェント"),
        ("crates/zephium-core/src/commands.rs", 'Keys::same("CmdOrCtrl+Shift+A")'),
        ("frame/src/features/hoshikun-search/components/HoshikunSearch.svelte", "Hoshikun(GPT)"),
        ("frame/src/shared/pixel/palette.ts", "PALETTES"),
        ("scripts/ci/annotate-build.mjs", "zephium-desktop"),
    ]
    for rel, needle in checks:
        path = repo / rel
        if not path.exists():
            raise SystemExit(f"[import][FAIL] missing: {rel}")
        if needle not in path.read_text(encoding="utf-8"):
            raise SystemExit(f"[import][FAIL] {rel} does not contain {needle!r}")
    print("[import] validation passed: the fork's marks are all in place")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=".", help="path to the Zephium checkout")
    parser.add_argument("--upstream-sha", default="", help="ignored; the patch pins its own commit")
    args = parser.parse_args()
    repo = Path(args.repo).resolve()
    if not (repo / "desktop/tauri.conf.json").exists():
        raise SystemExit(f"[import] not a Zephium checkout: {repo}")

    head = reset_to_pinned(repo)
    patch = repo.parent / "fafalium.patch"
    fetch_patch(patch)
    apply_patch(repo, patch)
    validate(repo)
    print(f"[import] done: {repo} is the Fafalium source at {head[:8]} + patch")


if __name__ == "__main__":
    main()
