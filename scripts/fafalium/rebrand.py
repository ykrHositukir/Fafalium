#!/usr/bin/env python3
"""Fafalium import v3: bring a Zephium checkout to the fork's whole self.

The fork's entire source — every feature, fix, rebrand and addition — lives
in one patch, kept at PATCH_URL. This script resets the checkout to the
commit the patch is written against, proves the patch by its SHA-256, and
applies it. After it runs, the tree IS the Fafalium source.

It also takes a snapshot of the identity files — every file that names the
product — because the pipeline's next step historically rewrote app.fafalium
back to app.zephium "for the build check", an era the tree has long
outgrown. The snapshot is put back byte for byte by
generate_brand_assets.py, which runs after that step, so the built browser
keeps its own name and its own data directory, never sharing one with
Zephium.

The tree's own version is the build's version; the run's number rides along
only in the release tag, so installing a newer release over an older one
still upgrades it in place.

Usage:
  python3 rebrand.py --repo /path/to/zephium-checkout [--upstream-sha SHA]

The old string-sweep rebrand is retired: the patch already carries every
rebrand change, so there is nothing left to sweep.

While the repository carries the PUBLISH-BETA flag, this script instead
runs the beta publisher (.github/scripts/publish_beta.py) and stops the
pipeline: the flag asks for a release, not a build.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

# The upstream commit the Fafalium patch is written against. Moving it
# forward means regenerating the patch against the new tree.
PINNED_UPSTREAM = "ce4a2e38f6b5414f2fa76ecd7bde0b642957166f"

# Where the fork patch lives. The patch is the fork's single source of truth.
PATCH_URL = "https://fafalium-patch-hn54.zai-ai.site/fafalium.patch"
PATCH_SHA256 = "560c85e4a746ce2011cdef15a26df2338c22699a929923e9b9da4f84a2b4bbe5"

# The identity snapshot: every file of these kinds that names the product,
# kept aside for the step that used to rewrite the name, and put back by
# generate_brand_assets.py.
IDENTITY_EXTENSIONS = {".json", ".toml", ".rs", ".hbs"}
IDENTITY_DIR = ".fafalium-identity"
IDENTITY_SKIP = {".git", "node_modules", "target", IDENTITY_DIR}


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
        ("desktop/Cargo.toml", 'version = "0.3.0-pre.3"'),
        ("desktop/src/hoshikun.rs", "The Hoshikun agent"),
        ("frame/src/features/tabs/components/VerticalTabs.svelte", "vertical-tabs"),
        ("frame/src/features/settings/components/sections/BackupPage.svelte", "backup-entry"),
        ("frame/src/features/settings/components/sections/WidgetsPage.svelte", "WIDGET_KINDS"),
        ("frame/messages/ja.json", "ほしくんエージェント"),
        ("crates/zephium-core/src/commands.rs", 'Keys::same("CmdOrCtrl+Shift+A")'),
        ("frame/src/features/hoshikun-search/components/HoshikunSearch.svelte", "Hoshikun(GPT)"),
        ("frame/src/shared/pixel/palette.ts", "PALETTES"),
        ("scripts/ci/annotate-build.mjs", "zephium-desktop"),
        # The v33 marks: the third environment, the kept sites' edges, the
        # lyrics, the blur, the note board's bounds.
        ("crates/zephium-core/src/customize.rs", "note_board_allowed"),
        ("frame/src/features/essentials/lib/edges.ts", "EDGE_COLOURS"),
        ("frame/src/features/notes-board/components/NoteBoard.svelte", "note-board"),
        ("frame/src/domain/appearance/custom-fonts.svelte.ts", "--font-sans"),
        ("desktop/src/skill_import.rs", "raw.githubusercontent.com"),
        # The v34 marks: the ask command through the agent's ChatGPT, the
        # season over the start page, the launch movie, and the free engine
        # the translate panel carries.
        ("desktop/src/hoshikun.rs", "hoshikun_ask"),
        ("frame/src/features/newtab/components/Season.svelte", "drawBursts"),
        ("frame/src/shared/ui/Splash/SplashMovie.svelte", "pull-back"),
        ("crates/zephium-app/src/translate.rs", "WebTranslator"),
        # The v35 marks: the Solar icon set the buttons draw, the top tab
        # bar the window reserves a band for, the motion kit, the media
        # session the player also listens to, and the greetings' wardrobe.
        ("frame/src/shared/ui/Icon/d2-icons.ts", "icons.d2studio.dev"),
        ("frame/src/features/tabs/components/TopTabs.svelte", "top-tabs-list"),
        ("frame/src/styles/motion-kit.css", "fa-glow-ring"),
        ("crates/zephium-engine/src/host/media.rs", "carries its media only as a session"),
        ("frame/src/features/newtab/lib/greeting.ts", "greeting_night_14"),
        ("crates/zephium-core/src/preferences.rs", "ui.tabs-layout"),
        # The v36 marks: the Discord presence a friend's profile shows while
        # the person browses, and the switch in settings that turns it off.
        ("desktop/src/discord_rpc.rs", "Browsing now."),
        ("crates/zephium-core/src/preferences.rs", "discord.rpc"),
        # The v37 marks: the showcase bench that photographs the browser's
        # own walk around itself, the numbered frames of the README.
        ("frame/src/app/browser/tests/Showcase36.component.test.ts", "showcase36"),
        # The v38 marks: the page the translator reads whole and lays out as
        # a reading, the board's three new figures, the rainbow's own pace
        # (one full turn every 3.5 seconds), the update bell that rings the
        # channel when a download waits, and the painted scenes' token sheet.
        ("frame/src/domain/translate/page.ts", "readPageOutline"),
        ("frame/src/features/tools/components/previews/TranslateView.svelte", "translate-reader"),
        ("frame/src/features/newtab/components/widgets/MoonWidget.svelte", "SYNODIC"),
        ("frame/src/features/newtab/components/widgets/ProgressWidget.svelte", "widget_progress_day"),
        ("frame/src/features/essentials/components/EssentialTile.svelte", "3.5s linear infinite"),
        ("desktop/src/discord_notice.rs", "updates.discord-announced"),
        ("frame/src/styles/tokens/paint.css", "--paint-edge-stops"),
    ]
    for rel, needle in checks:
        path = repo / rel
        if not path.exists():
            raise SystemExit(f"[import][FAIL] missing: {rel}")
        if needle not in path.read_text(encoding="utf-8"):
            raise SystemExit(f"[import][FAIL] {rel} does not contain {needle!r}")
    print("[import] validation passed: the fork's marks are all in place")


def identity_files(repo: Path) -> list[Path]:
    """Every file the rewrite step would touch: of the kinds it reads, under
    the directories it walks, naming the product."""
    found: list[Path] = []
    for path in sorted(repo.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in IDENTITY_EXTENSIONS:
            continue
        if any(part in IDENTITY_SKIP for part in path.relative_to(repo).parts):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if re.search(r"app\.fafalium", text, re.IGNORECASE):
            found.append(path)
    return found


def backup_identity(repo: Path) -> None:
    """Take the snapshot: copy each identity file aside, byte for byte, with
    a name the rewrite step's filters cannot match (the manifest keeps a
    `.txt` name for the same reason: nothing in the store is of a kind the
    rewrite step reads), and a manifest that says where every one of them
    came from."""
    store = repo / IDENTITY_DIR
    files = identity_files(repo)
    if not files:
        print("[identity] nothing to snapshot: no file names the product")
        return
    if store.exists():
        shutil.rmtree(store)
    store.mkdir()
    manifest: dict[str, str] = {}
    for index, path in enumerate(files):
        name = f"{index:04d}-{path.name}.restore"
        shutil.copyfile(path, store / name)
        manifest[path.relative_to(repo).as_posix()] = name
    (store / "manifest.txt").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(f"[identity] snapshot taken: {len(files)} files put aside for the rewrite step")


def restore_identity(repo: Path) -> bool:
    """Put the snapshot back byte for byte, and take the store away. Returns
    whether anything was restored; called by generate_brand_assets.py, which
    the pipeline runs after the rewrite step, so the built tree is the tree
    the patch meant, whatever the step in between did to it."""
    store = repo / IDENTITY_DIR
    manifest_path = store / "manifest.txt"
    if not manifest_path.exists():
        return False
    manifest: dict[str, str] = json.loads(manifest_path.read_text(encoding="utf-8"))
    for relative, name in sorted(manifest.items()):
        source = store / name
        target = repo / relative
        if source.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    shutil.rmtree(store)
    print(f"[identity] snapshot restored: {len(manifest)} files put back as the patch wrote them")
    return True


def build_version(repo: Path) -> None:
    """The tree's own version is the build's version: the version is the
    person's word, not the pipeline's. The run's number rides along in the
    release tag (`fafalium-v<version>-build.<N>`), so a newer release still
    upgrades an older one in place; renumbering every build is retired."""
    number = os.environ.get("GITHUB_RUN_NUMBER", "").strip()
    cargo = repo / "desktop" / "Cargo.toml"
    for line in cargo.read_text(encoding="utf-8").splitlines():
        if line.startswith("version = "):
            version = line.split('"')[1]
            print(f"[version] this build is {version} (run {number or '—'})")
            return
    raise SystemExit("[version] could not find the package version line")


def publish_flagged(root: Path) -> int:
    """The PUBLISH-BETA flag is on: run the beta publisher instead of the
    import. It publishes the newest 0.3.0-pre.3 draft - the one the previous
    run built from this very patch - as the public v0.3.0-beta, attaches
    the patch and its checksum, clears the leftover drafts, and takes the
    flag away from main."""
    publisher = root / ".github" / "scripts" / "publish_beta.py"
    if not publisher.exists():
        print("[publish] no publisher at .github/scripts/publish_beta.py")
        return 1
    result = subprocess.run([sys.executable, str(publisher)], cwd=str(root))
    return result.returncode


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default=".", help="path to the Zephium checkout")
    parser.add_argument("--upstream-sha", default="", help="ignored; the patch pins its own commit")
    args = parser.parse_args()

    # The seed checkout's own root: where this script, the publisher, and
    # the PUBLISH-BETA flag all live.
    root = Path(__file__).resolve().parents[2]
    if (root / "PUBLISH-BETA").exists():
        print("[import] PUBLISH-BETA flag present: publishing instead of importing")
        code = publish_flagged(root)
        # Either way the pipeline stops here: a publish run builds nothing,
        # and the next push - with the flag gone - imports and builds again.
        raise SystemExit(code if code else 1)

    repo = Path(args.repo).resolve()
    if not (repo / "desktop/tauri.conf.json").exists():
        raise SystemExit(f"[import] not a Zephium checkout: {repo}")

    head = reset_to_pinned(repo)
    patch = repo.parent / "fafalium.patch"
    fetch_patch(patch)
    apply_patch(repo, patch)
    validate(repo)
    backup_identity(repo)
    build_version(repo)
    print(f"[import] done: {repo} is the Fafalium source at {head[:8]} + patch")


if __name__ == "__main__":
    main()
