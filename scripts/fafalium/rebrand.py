#!/usr/bin/env python3
"""Fafalium rebrand: turn a Zephium checkout into the Fafalium baseline.

Design rules (from the Fafalium project requirements):
- Only user-visible branding changes. Internal contracts are preserved:
  crate names (zephium-*), Rust module identifiers (zephium_*), Tauri IPC
  binding names, custom URI schemes (zephium-media / zephium-preview),
  keychain/vault service strings ("app.zephium.*"), the stored default-theme
  preset id ("zephium"), QA harness identities in build.rs, and the vendored
  crates are all left untouched.
- Every edit is an exact string replacement or a whole-word sweep of the
  capitalized brand name; the script fails loudly if any expectation is not
  met, so it can be re-run safely (it is idempotent).

Usage: python3 rebrand.py --repo /path/to/zephium-checkout
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

FAFALIUM_REPO_URL = "https://github.com/ykrHositukir/Fafalium"
UPSTREAM_URL = "https://github.com/zephium-browser/Zephium"

# ---------------------------------------------------------------- templates

FAFALIUM_README = """# Fafalium Browser

Fafalium is a next-generation desktop browser built on the open-source
[Zephium](https://github.com/zephium-browser/Zephium) codebase. This
repository carries the Fafalium baseline: the Zephium source with the
Fafalium brand identity applied, plus the build pipeline that produces the
Windows installer.

## Status: baseline rebrand (Zephium 1.0.5 base)

This baseline keeps every existing browser capability: the tabbed browsing
core, the Rust engine and security model, the Tauri IPC contracts, profile
storage, ad-blocker seeds, and the Svelte UI. It changes identity, not
behavior.

### What changed

- Product name, window titles, publisher and copyright metadata: Zephium -> Fafalium
- Tauri identifier: `app.zephium` -> `app.fafalium` (Fafalium keeps its own
  fresh profile directory; Zephium data migration is planned in a later phase)
- Application icons, NSIS installer artwork, brand logo and wordmark assets
- User-visible UI strings (menus, onboarding, AI panel, update dialogs)
- Favicon-probe user agent: `Fafalium-Agent-Browser/0.1`
- Updater endpoint now points at this repository

### What intentionally stays internal (by design)

Per the Fafalium project rules, contracts that are not user-facing were not
renamed: crate names (`zephium-*`), IPC binding names, the `zephium-media` /
`zephium-preview` URI schemes, credential-vault service strings
(`app.zephium.*`), QA harness identities, the vendored adblock crate, the
stored theme preset id `zephium`, and public asset file names (their contents
are already Fafalium artwork).

## Build

### GitHub Actions (recommended)

1. Open the **Actions** tab.
2. Run **Fafalium bootstrap** once (populates `main` and builds the first
   installer), or **Fafalium build** on any later commit.
3. Download `Fafalium-Setup-x64.exe` from the run artifacts, or from the
   draft release that the run creates.

### Locally on Windows 11 x64

- Node 24 (`.node-version`), pnpm 11 (`corepack enable`), Rust (pinned by
  `rust-toolchain.toml`), WebView2 runtime.
- `pnpm install --frozen-lockfile`
- `cd desktop && pnpm tauri build --bundles nsis`
- The installer lands in `target/release/bundle/nsis/`.

## Updates and signing

`desktop/tauri.conf.json` configures the updater against this repository,
while keeping the upstream public key. Because Fafalium releases are not yet
signed with a matching private key, update checks fail closed (no update is
installed). To ship signed updates, generate your own key pair
(`cargo tauri signer generate`) and replace `plugins.updater.pubkey` plus the
`TAURI_SIGNING_PRIVATE_KEY*` secrets in CI.

## License and attribution

Fafalium inherits Zephium's licensing: MPL-2.0 for the main source, with
CC-BY-SA-3.0 / GPL-3.0 filter lists and their notices bundled under
`licenses/` in the installer. The upstream LICENSE file is preserved
verbatim. Zephium is a project of the Zephium authors
(https://github.com/zephium-browser/Zephium); the Fafalium name, logo and
wordmark are the Fafalium project's own artwork. Upstream screenshot and
image assets that remain in the tree (`.github/assets/`, unused by this
README) are Zephium's and are not reused as Fafalium marketing material.

## Roadmap

- [x] Phase 1: full source acquisition and build-system analysis
- [x] Phase 3 (identity part): brand, icons, installer artwork, UI strings
- [ ] Phase 2: feature design documents (start page, widgets, translation, themes)
- [ ] Phase 4: new start page (pixel animation, widgets, speed dial)
- [ ] Phase 5: translation engine and background/theme customization
- [ ] Phase 6: ergonomics (resizable popups, sidebar, traffic-light buttons, shortcuts)
- [ ] Phase 7: data migration from Zephium, backup and crash recovery
- [ ] Phase 8: regression testing on Windows 11
- [ ] Phase 9: signed release pipeline
"""

ZEPHIUM_TEXT_SVG = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="267" '
    'viewBox="0 0 800 267">\n'
    '  <defs>\n'
    '    <linearGradient id="fg" x1="0" y1="0" x2="1" y2="1">\n'
    '      <stop offset="0" stop-color="#4f46e5"/>\n'
    '      <stop offset="1" stop-color="#06b6d4"/>\n'
    '    </linearGradient>\n'
    '  </defs>\n'
    '  <rect x="32" y="32" width="203" height="203" rx="52" fill="url(#fg)"/>\n'
    '  <path d="M104 84h80v26h-50v22h44v26h-44v45h-30z" fill="#ffffff"/>\n'
    '  <circle cx="216" cy="80" r="12" fill="#22d3ee"/>\n'
    '  <text x="272" y="176" font-family="Segoe UI, Arial, sans-serif" '
    'font-size="104" font-weight="700" fill="#e5e7eb">Fafalium</text>\n'
    '</svg>\n'
)

ZEPHIUM_WORDMARK_SVG = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<svg xmlns="http://www.w3.org/2000/svg" width="585" height="84" '
    'viewBox="105 90 585 84">\n'
    '  <defs>\n'
    '    <linearGradient id="wg" x1="0" y1="0" x2="1" y2="0">\n'
    '      <stop offset="0" stop-color="#4f46e5"/>\n'
    '      <stop offset="1" stop-color="#06b6d4"/>\n'
    '    </linearGradient>\n'
    '  </defs>\n'
    '  <path d="M140 108h52v16h-32v14h28v16h-28v28h-20z" fill="url(#wg)"/>\n'
    '  <text x="204" y="152" font-family="Segoe UI, Arial, sans-serif" '
    'font-size="52" font-weight="700" fill="url(#wg)">Fafalium</text>\n'
    '</svg>\n'
)

# ------------------------------------------------------- exact file edits
# (path, [(old, new), ...]) - every "old" must exist exactly, else hard fail.

def _edits_tauri_conf() -> tuple[str, list[tuple[str, str]]]:
    return (
        "desktop/tauri.conf.json",
        [
            ('"productName": "Zephium"', '"productName": "Fafalium"'),
            ('"identifier": "app.zephium"', '"identifier": "app.fafalium"'),
            ('"title": "Zephium"', '"title": "Fafalium"'),
            ('"publisher": "Zephium"', '"publisher": "Fafalium"'),
            ('"copyright": "Copyright © 2026 Zephium"', '"copyright": "Copyright © 2026 Fafalium Project"'),
            ('"homepage": "https://zephium.app"', f'"homepage": "{FAFALIUM_REPO_URL}"'),
            (
                "licenses/Zephium-MPL-2.0.txt",
                "licenses/Fafalium-MPL-2.0.txt",
            ),
            (
                "https://github.com/zephium-browser/Zephium/releases/latest/download/latest.json",
                f"{FAFALIUM_REPO_URL}/releases/latest/download/latest.json",
            ),
        ],
    )


EXACT_EDITS: list[tuple[str, list[tuple[str, str]]]] = [
    _edits_tauri_conf(),
    (
        "desktop/tauri.windows.conf.json",
        [('"title": "Zephium"', '"title": "Fafalium"')],
    ),
    # Platform/dev overrides keep their identifiers but gain the new brand.
    ("desktop/tauri.linux.conf.json", [('"title": "Zephium"', '"title": "Fafalium"')]),
    ("desktop/tauri.dev.conf.json", [('"productName": "Zephium Dev"', '"productName": "Fafalium Dev"')]),
    (
        "desktop/build.rs",
        [
            ('("../LICENSE", "licenses/Zephium-MPL-2.0.txt")', '("../LICENSE", "licenses/Fafalium-MPL-2.0.txt")'),
            ('"Name=Zephium",', '"Name=Fafalium",'),
        ],
    ),
    (
        "desktop/src/favicon_probe.rs",
        [
            ('"Zephium-Agent-Browser/0.1"', '"Fafalium-Agent-Browser/0.1"'),
            ('"user-agent: zephium-agent-browser"', '"user-agent: fafalium-agent-browser"'),
        ],
    ),
    (
        "desktop/windows/installer-hooks.nsh",
        [
            ("; Zephium registers itself as a browser per user",
             "; Fafalium registers itself as a browser per user"),
        ],
    ),
    ("package.json", [('"name": "zephium"', '"name": "fafalium"')]),
    ("desktop/package.json", [('"name": "@zephium/desktop"', '"name": "@fafalium/desktop"')]),
    # User-facing repository links point at the Fafalium repository. The
    # zephium.app website/docs/changelog links stay: they are real pages and
    # the changelog documents exactly the imported 1.0.5 version.
    (
        "frame/src/features/settings/lib/links.ts",
        [('"https://github.com/zephium-browser/Zephium"', f'"{FAFALIUM_REPO_URL}"')],
    ),
    (
        "frame/src/features/updates/lib/present.ts",
        [
            (
                '"https://github.com/zephium-browser/Zephium/issues/new?template=bug_report.yml"',
                f'"{FAFALIUM_REPO_URL}/issues/new?template=bug_report.yml"',
            )
        ],
    ),
    (
        "frame/src/features/settings/tests/AboutPage.component.test.ts",
        [
            (
                '["GitHub", "https://github.com/zephium-browser/Zephium"]',
                f'["GitHub", "{FAFALIUM_REPO_URL}"]',
            )
        ],
    ),
    # Runtime-derived data/log paths documented for users follow the new identifier.
    (
        ".github/ISSUE_TEMPLATE/bug_report.yml",
        [("%APPDATA%\\app.zephium", "%APPDATA%\\app.fafalium"),
         ("~/Library/Logs/app.zephium", "~/Library/Logs/app.fafalium")],
    ),
    ("SECURITY.md", [("app.zephium\\web-content", "app.fafalium\\web-content")]),
]

# Whole-word, capitalized-only sweep. Lowercase identifiers (zephium_*,
# zephium-*, "zephium" preset id, URI schemes) are untouched by construction.
BRAND_RE = re.compile(r"\bZephium\b")

SWEEP_DIRS = ["frame/src", "docs"]
SWEEP_FILES = [
    "CONTRIBUTING.md",
    "SECURITY.md",
    ".github/ISSUE_TEMPLATE/bug_report.yml",
    ".github/ISSUE_TEMPLATE/feature_request.yml",
    ".github/ISSUE_TEMPLATE/config.yml",
    ".github/RELEASE.md",
]
SWEEP_EXTS = {".ts", ".svelte", ".md", ".yml", ".yaml", ".mjs", ".js", ".json", ".html", ".css"}

# Paths that must never be modified by the sweep.
PROTECTED = ("crates/", "vendor/", "xtask/", "eval/", "desktop/", "assets/")


def repo_path(repo: Path, rel: str) -> Path:
    p = repo / rel
    if not p.exists():
        raise SystemExit(f"[rebrand] expected file is missing: {rel}")
    return p


def apply_exact_edits(repo: Path) -> int:
    changed = 0
    for rel, pairs in EXACT_EDITS:
        p = repo_path(repo, rel)
        text = p.read_text(encoding="utf-8")
        for old, new in pairs:
            if old in text:
                text = text.replace(old, new)
                changed += 1
            elif new in text:
                pass  # idempotent re-run
            else:
                raise SystemExit(f"[rebrand] pattern not found in {rel}: {old!r}")
        p.write_text(text, encoding="utf-8", newline="\n")
    return changed


def sweep_brand(repo: Path) -> int:
    count = 0
    targets: list[Path] = []
    for d in SWEEP_DIRS:
        root = repo / d
        if root.exists():
            targets.extend(p for p in root.rglob("*") if p.is_file())
    for rel in SWEEP_FILES:
        p = repo / rel
        if p.exists():
            targets.append(p)
    for p in targets:
        rel = p.relative_to(repo).as_posix()
        if rel.startswith(PROTECTED) or p.suffix.lower() not in SWEEP_EXTS:
            continue
        text = p.read_text(encoding="utf-8", errors="strict")
        if "Zephium" in text:
            # Protect upstream repository references: URLs stay valid links
            # and act as attribution to the Zephium authors (test fixtures
            # referencing the upstream repo also stay consistent).
            UPSTREAM = "zephium-browser/Zephium"
            TOKEN = "@@fafalium-upstream-url@@"
            guarded = text.replace(UPSTREAM, TOKEN)
            new_text = BRAND_RE.sub("Fafalium", guarded).replace(TOKEN, UPSTREAM)
            if new_text != text:
                p.write_text(new_text, encoding="utf-8", newline="\n")
                count += text.count("Zephium") - text.count(UPSTREAM)
    return count


def write_identity_files(repo: Path) -> None:
    (repo / "README.md").write_text(FAFALIUM_README, encoding="utf-8", newline="\n")
    (repo / "frame/public/zephium-text.svg").write_text(ZEPHIUM_TEXT_SVG, encoding="utf-8", newline="\n")
    (repo / "frame/public/zephium-wordmark.svg").write_text(ZEPHIUM_WORDMARK_SVG, encoding="utf-8", newline="\n")
    commit = ""
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=False
        ).stdout.strip()
    except Exception:
        pass
    marker = (
        f"source: {UPSTREAM_URL}\n"
        f"commit: {commit or 'unknown'}\n"
        "rebranded-by: scripts/fafalium/rebrand.py\n"
        "brand: Fafalium\n"
    )
    (repo / ".fafalium-source").write_text(marker, encoding="utf-8", newline="\n")


def git_grep(repo: Path, pattern: str, pathspec: str) -> int:
    r = subprocess.run(
        ["git", "grep", "-c", "-E", pattern, "--", pathspec],
        cwd=repo, capture_output=True, text=True, check=False,
    )
    if r.returncode == 1:
        return 0  # no matches
    if r.returncode != 0:
        raise SystemExit(f"[rebrand] git grep failed: {r.stderr}")
    return sum(int(line.rsplit(":", 1)[1]) for line in r.stdout.strip().splitlines())


def validate(repo: Path) -> None:
    problems: list[str] = []

    conf = json.loads((repo / "desktop/tauri.conf.json").read_text(encoding="utf-8"))
    if conf["productName"] != "Fafalium":
        problems.append("tauri.conf productName")
    if conf["identifier"] != "app.fafalium":
        problems.append("tauri.conf identifier")
    if conf["app"]["windows"][0]["title"] != "Fafalium":
        problems.append("tauri.conf window title")
    if conf["bundle"]["publisher"] != "Fafalium":
        problems.append("tauri.conf publisher")
    csp = conf["app"]["security"]["csp"]["img-src"]
    if "zephium-media:" not in csp:
        problems.append("zephium-media scheme must stay in CSP (internal contract)")

    build_rs = (repo / "desktop/build.rs").read_text(encoding="utf-8")
    if "Fafalium-MPL-2.0.txt" not in build_rs:
        problems.append("build.rs license name")
    if "Zephium-MPL-2.0.txt" in build_rs:
        problems.append("build.rs old license name still present")
    if '"Name=Fafalium",' not in build_rs:
        problems.append("build.rs .desktop Name")
    if "app.zephium.protection-qa" not in build_rs:
        problems.append("build.rs QA identities must stay untouched")
    if "Zephium Extensions QA" not in build_rs:
        problems.append("build.rs QA product names must stay untouched")

    probe = (repo / "desktop/src/favicon_probe.rs").read_text(encoding="utf-8")
    if '"Fafalium-Agent-Browser/0.1"' not in probe:
        problems.append("favicon probe UA")

    if git_grep(repo, r"\bZephium\b", "frame/src") != git_grep(
        repo, "zephium-browser/Zephium", "frame/src"
    ):
        problems.append("capitalized Zephium remains outside protected upstream refs")
    if git_grep(repo, "Sign in to Fafalium", "frame/src") == 0:
        problems.append("sign-in string not rebranded")
    links = (repo / "frame/src/features/settings/lib/links.ts").read_text(encoding="utf-8")
    if FAFALIUM_REPO_URL not in links:
        problems.append("About GitHub link must point at the Fafalium repo")
    if "zephium.app" not in links:
        problems.append("website links must stay valid (attribution)")
    report = (repo / "frame/src/features/updates/lib/present.ts").read_text(encoding="utf-8")
    if f"{FAFALIUM_REPO_URL}/issues" not in report:
        problems.append("bug-report URL must point at the Fafalium repo")
    broken = git_grep(repo, "zephium-browser/Fafalium", "frame/src docs")
    if broken != 0:
        problems.append("mixed-brand URLs found (zephium-browser/Fafalium)")

    # Internal contracts untouched.
    if git_grep(repo, r"zephium-media:", "desktop/tauri.conf.json") == 0:
        problems.append("zephium-media scheme removed from CSP")
    vault = (repo / "crates/zephium-account/src/vault.rs").read_text(encoding="utf-8")
    if '"app.zephium.account"' not in vault:
        problems.append("vault service string must stay untouched")

    readme = (repo / "README.md").read_text(encoding="utf-8")
    if "Fafalium" not in readme or UPSTREAM_URL not in readme:
        problems.append("README identity/attribution")

    if problems:
        for pr in problems:
            print(f"[rebrand][FAIL] {pr}", file=sys.stderr)
        raise SystemExit(1)
    print("[rebrand] validation passed")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".", help="path to the Zephium checkout")
    args = ap.parse_args()
    repo = Path(args.repo).resolve()
    if not (repo / "desktop/tauri.conf.json").exists():
        raise SystemExit(f"[rebrand] not a Zephium checkout: {repo}")

    exact = apply_exact_edits(repo)
    swept = sweep_brand(repo)
    write_identity_files(repo)
    print(f"[rebrand] exact edits applied: {exact}")
    print(f"[rebrand] brand sweep applied to {swept} occurrences")
    validate(repo)


if __name__ == "__main__":
    main()
