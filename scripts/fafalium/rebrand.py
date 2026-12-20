#!/usr/bin/env python3
"""Fafalium rebrand v2: turn a Zephium checkout into the Fafalium baseline.

What this script changes (everything a person can see):
  - Product name, window titles, publisher/copyright, homepage, updater endpoint
  - The native UI strings inside the Rust desktop app (menus, dialogs, alert
    texts, export file names, default-browser registration, login-item name)
  - Every user-facing string in the frame's 13 shipped language catalogs
  - The i18n keys that the native menu system derives from English labels
  - HTML titles, README, docs, GitHub templates
  - Brand artwork is handled by generate_brand_assets.py (icons, installer art)

What deliberately stays internal (project rules: no contract changes):
  - Tauri identifier `app.zephium` — desktop/build.rs hard-validates the Linux
    identity to exactly this value, and updates.rs gates the updater on it.
  - Crate names (zephium-*), Rust module identifiers, IPC binding names
  - URI schemes zephium-media: / zephium-preview: and their CSP entries
  - Keychain/vault service strings ("app.zephium.*"), the "zephium" theme
    preset id, paraglide message keys other than the native_* label keys
  - QA harness identities in build.rs and the probe configurations
  - Vendored crates, Cargo package names, pnpm lockfile

The script is idempotent and fails loudly on any unexpected state.

Usage:
  python3 rebrand.py --repo /path/to/zephium-checkout [--upstream-sha SHA]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

FAFALIUM_REPO_URL = "https://github.com/ykrHositukir/Fafalium"
FAFALIUM_ISSUES_URL = f"{FAFALIUM_REPO_URL}/issues"
UPSTREAM_URL = "https://github.com/zephium-browser/Zephium"
UPSTREAM_RAW = "zephium-browser/Zephium"

# ---------------------------------------------------------------- templates

FAFALIUM_README = """# Fafalium Browser

Fafalium is a Windows desktop browser built on the open-source
[Zephium](https://github.com/zephium-browser/Zephium) codebase. This repository
carries the Fafalium baseline: the Zephium source with the Fafalium brand
applied everywhere a person can see it, plus the pipeline that builds the
Windows installer.

## Status: baseline rebrand (Zephium base, built by GitHub Actions)

The baseline keeps every existing browser capability: the tabbed browsing
core, the Rust engine and security model, the Tauri IPC contracts, profile
storage, ad-blocker seeds, and the Svelte UI in all 13 shipped languages.
It changes identity, not behavior.

### What changed (user-visible)

- Product name, window titles, publisher and copyright metadata: Zephium -> Fafalium
- Application icons, NSIS installer artwork, brand logo and wordmark assets
- All UI strings in all 13 language catalogs, including the native menus,
  startup/error dialogs, update prompts and onboarding
- Native menu labels (Quit/About/Hide/Help), default-browser registration,
  login-item name, export file names, diagnostic report headers
- Favicon-probe user agent: `Fafalium-Agent-Browser/0.1`
- Help / bug-report / About links point at this repository
- Updater endpoint points at this repository's releases

### What intentionally stays internal (by design)

Per the Fafalium project rules, contracts that are not user-facing were not
renamed: the Tauri identifier `app.zephium` (hard-validated by
`desktop/build.rs` and used for the data folder), crate names (`zephium-*`),
IPC binding names, the `zephium-media` / `zephium-preview` URI schemes,
credential-vault service strings (`app.zephium.*`), the stored theme preset
id `zephium`, QA harness identities, the vendored adblock crate, Cargo package
names and the pnpm lockfile.

### How this repository is maintained

`main` is a generated mirror: the bootstrap workflow imports the upstream
Zephium tree, applies `scripts/fafalium/rebrand.py` and
`scripts/fafalium/generate_brand_assets.py`, commits the result (see
`.fafalium-source` for the imported revision) and builds the installer.
Editing the scripts and pushing re-imports automatically; hand edits to the
generated tree are replaced by the next import.

## Build

### GitHub Actions (recommended)

1. Open the **Actions** tab.
2. Run **Fafalium bootstrap** once (imports the source and builds the first
   installer), or **Fafalium build** on any later commit.
3. Download `Fafalium-Setup-x64.exe` from the run artifacts or from the
   release the run publishes.

### Locally on Windows 11 x64

- Node 24 (`.node-version`), pnpm 11 (`corepack enable`), Rust (pinned by
  `rust-toolchain.toml`), WebView2 runtime.
- `pnpm install --frozen-lockfile`
- `cd desktop && pnpm tauri build --bundles nsis`
- The installer lands in `target/release/bundle/nsis/`.

## Updates and signing

The Windows installer is not code-signed; Windows SmartScreen may ask for
confirmation before running it. `desktop/tauri.conf.json` keeps the updater
configured against this repository's releases while retaining the upstream
public key: because Fafalium builds are not signed with the matching private
key, update checks fail closed (nothing is installed). To ship signed
updates, generate your own key pair (`cargo tauri signer generate`), replace
`plugins.updater.pubkey` and provide the `TAURI_SIGNING_PRIVATE_KEY*` secrets.

## License and attribution

Fafalium inherits Zephium's licensing: MPL-2.0 for the main source, with
CC-BY-SA-3.0 / GPL-3.0 filter lists and their notices bundled under
`licenses/` in the installer. The upstream LICENSE file is preserved
verbatim. Zephium is a project of the Zephium authors
(https://github.com/zephium-browser/Zephium); the Fafalium name, logo and
wordmark are the Fafalium project's own artwork.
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
# (path, [(old, new), ...]) - applied first; every "old" must exist exactly,
# or "new" must already be present (idempotent re-run); otherwise hard fail.

EXACT_EDITS: list[tuple[str, list[tuple[str, str]]]] = [
    (
        "desktop/tauri.conf.json",
        [
            ('"productName": "Zephium"', '"productName": "Fafalium"'),
            # The identifier intentionally stays app.zephium: desktop/build.rs
            # hard-validates the Linux identity to exactly that value and
            # updates.rs gates the production updater on it.
            ('"title": "Zephium"', '"title": "Fafalium"'),
            ('"publisher": "Zephium"', '"publisher": "Fafalium"'),
            ('"copyright": "Copyright © 2026 Zephium"',
             '"copyright": "Copyright © 2026 Fafalium Project"'),
            ('"homepage": "https://zephium.app"', f'"homepage": "{FAFALIUM_REPO_URL}"'),
            ('"licenses/Zephium-MPL-2.0.txt"', '"licenses/Fafalium-MPL-2.0.txt"'),
            (
                f'"{UPSTREAM_URL}/releases/latest/download/latest.json"',
                f'"{FAFALIUM_REPO_URL}/releases/latest/download/latest.json"',
            ),
        ],
    ),
    ("desktop/tauri.windows.conf.json", [('"title": "Zephium"', '"title": "Fafalium"')]),
    # Linux keeps productName "app.zephium" (build.rs validates it); only the
    # window title is user-visible there.
    ("desktop/tauri.linux.conf.json", [('"title": "Zephium"', '"title": "Fafalium"')]),
    (
        "desktop/tauri.dev.conf.json",
        [('"productName": "Zephium Dev"', '"productName": "Fafalium Dev"')],
    ),
    (
        "desktop/build.rs",
        [
            # Pair with tauri.conf.json bundle.resources, both sides together.
            ('("../LICENSE", "licenses/Zephium-MPL-2.0.txt")',
             '("../LICENSE", "licenses/Fafalium-MPL-2.0.txt")'),
            # Pair with the .desktop template edit below; build.rs validates
            # the template contains exactly one `Name=` line.
            ('"Name=Zephium",', '"Name=Fafalium",'),
        ],
    ),
    # Pair with the build.rs expectation above.
    ("desktop/linux/zephium.desktop.hbs", [("Name=Zephium", "Name=Fafalium")]),
    (
        "desktop/src/favicon_probe.rs",
        [
            ('"Zephium-Agent-Browser/0.1"', '"Fafalium-Agent-Browser/0.1"'),
            ('"user-agent: zephium-agent-browser"', '"user-agent: fafalium-agent-browser"'),
        ],
    ),
    # Bug reports must land in the Fafalium repository.
    (
        "desktop/src/help.rs",
        [(f'ISSUES => Some("{UPSTREAM_URL}/issues")', f'ISSUES => Some("{FAFALIUM_ISSUES_URL}")')],
    ),
    (
        "desktop/src/startup_alert.rs",
        [
            (
                f'const ISSUES_URL: &str = "{UPSTREAM_URL}/issues";',
                f'const ISSUES_URL: &str = "{FAFALIUM_ISSUES_URL}";',
            )
        ],
    ),
    # menu_text derives the i18n key from the English label, so the catalog
    # key must be renamed together with the label sweep.
    (
        "desktop/src/menu_text.rs",
        [('"native_zephium_update_postponed",', '"native_fafalium_update_postponed",')],
    ),
    # Registration::for_product("Zephium Dev") is swept to "Fafalium Dev";
    # its derived prog-id prefix expectation must follow.
    (
        "desktop/src/default_browser/windows.rs",
        [('starts_with("ZephiumDev.")', 'starts_with("FafaliumDev.")')],
    ),
    (
        "desktop/windows/installer-hooks.nsh",
        [
            ("; Zephium registers itself as a browser per user",
             "; Fafalium registers itself as a browser per user"),
        ],
    ),
    (
        "frame/src/features/settings/lib/links.ts",
        [(f'"{UPSTREAM_URL}"', f'"{FAFALIUM_REPO_URL}"')],
    ),
    (
        "frame/src/features/updates/lib/present.ts",
        [
            (
                f'"{UPSTREAM_URL}/issues/new?template=bug_report.yml"',
                f'"{FAFALIUM_REPO_URL}/issues/new?template=bug_report.yml"',
            )
        ],
    ),
    (
        "frame/src/features/settings/tests/AboutPage.component.test.ts",
        [
            (
                f'["GitHub", "{UPSTREAM_URL}"]',
                f'["GitHub", "{FAFALIUM_REPO_URL}"]',
            )
        ],
    ),
    # The work sheet recognizes the hosted model by name. Legacy rows and
    # server data keep "zephium*" names while the provider now shows as
    # Fafalium, so the matcher must accept both.
    (
        "frame/src/features/work/components/objects/ZephiumMark.svelte",
        [
            (
                "/^zephium\\b/iu.test(name.trim())",
                "/^(zephium|fafalium)\\b/iu.test(name.trim())",
            )
        ],
    ),
]

# Values that must never be rebranded inside string literals: QA harness
# identities, ObjC/GTK class names, QA fixture phrases, and derived-id test
# vectors.
PROTECTED_VALUES = [
    "Zephium Extensions QA",
    "Zephium Protection QA",
    "Zephium Files Integration QA",
    "Zephium Work Integration",
    "Zephium Resources QA",
    "Zephium Work Rendering Probe",
    "Zephium Work Navigation Probe",
    "Zephium Agent Qualification",
    "Zephium Release Card",
    "Zephium release card",
    "Zephium local preparation witness",
    "Zephium test",
    "Zephium status page",
    "Zephium-Agent-Qualification",
    "ZephiumFixed",
    "ZephiumDev",
    # ObjC class names registered by the macOS engine and webext layers.
    "ZephiumAgenticProbeMessageHandler",
    "ZephiumAudioObserver",
    "ZephiumCaptureObserver",
    "ZephiumContentStage",
    "ZephiumDividerFeedback",
    "ZephiumExtensionMenuTarget",
    "ZephiumFindDelegate",
    "ZephiumFullscreenObserver",
    "ZephiumFullscreenStateStub",
    "ZephiumGeolocationProvider",
    "ZephiumHiddenPageLoadDelegate",
    "ZephiumNavigationObserver",
    "ZephiumNavigationPaintCover",
    "ZephiumOwnedInputProbeChrome",
    "ZephiumPageAssistBootHandler",
    "ZephiumPageGlowLayer",
    "ZephiumPointerCover",
    "ZephiumPointerGuardsWindow",
    "ZephiumPrincipalMessageHandler",
    "ZephiumPrivilegedUIDelegate",
    "ZephiumSemanticRuntimeMessageHandler",
    "ZephiumSidebarEdge",
    "ZephiumSidebarResizeControl",
    "ZephiumSidebarResizeGuide",
    "ZephiumStoreButtonHandler",
    "ZephiumWebExtControllerDelegate",
    "ZephiumWebExtCookieObserver",
    "ZephiumWebExtNotificationDelegate",
    "ZephiumWebExtPageDelegate",
    "ZephiumWebExtSocketDelegate",
    "ZephiumWebExtTab",
    "ZephiumWebExtWindow",
    "ZephiumWindowControls",
    UPSTREAM_RAW,  # upstream repository references stay as attribution
]

# "Zephium" as a standalone capitalized brand word. ASCII-only lookarounds
# instead of \b: CJK characters count as word characters for \b in Unicode
# mode, which would leave "Zephiumを終了" or "Zephium浏览器" unswept, while
# ASCII identifiers like ZephiumDev / ZephiumURL still never match. A
# trailing underscore stays sweepable (glob patterns such as
# "Zephium_*_x64-setup.exe"), a leading one marks an identifier.
BRAND_RE = re.compile(r"(?<![A-Za-z0-9_])Zephium(?![A-Za-z0-9])")
# German genitive ("stimmst du Zephiums ...") - the trailing ASCII 's' would
# otherwise block the main pattern.
POSSESSIVE_RE = re.compile(r"(?<![A-Za-z0-9_])Zephiums(?![A-Za-z0-9])")
NATIVE_KEY_RE = re.compile(r'"(native_[a-z0-9_]*?)zephium([a-z0-9_]*?)":')

# --------------------------------------------------- rust string sweeping

CHAR_LITERAL_RE = re.compile(r"'(\\.|[^\\'])'")


def _guard_tokens() -> list[tuple[str, str]]:
    return [(v, f"\x00G{i}\x00") for i, v in enumerate(PROTECTED_VALUES)]


def _rebrand_text_segment(segment: str) -> str:
    for value, token in _guard_tokens():
        segment = segment.replace(value, token)
    segment = POSSESSIVE_RE.sub("Fafaliums", segment)
    segment = BRAND_RE.sub("Fafalium", segment)
    for value, token in _guard_tokens():
        segment = segment.replace(token, value)
    return segment


def sweep_rust_source(text: str) -> tuple[str, int]:
    """Replace Zephium -> Fafalium only inside Rust string literals.

    Skips comments, char literals and lifetimes; understands normal, byte and
    raw strings (r"..." / r#"..."# / br#"..."#). Raw strings do not process
    escapes.
    """
    out: list[str] = []
    changed = 0
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            j = n if j == -1 else j
            out.append(text[i:j])
            i = j
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            depth, j = 1, i + 2
            while j < n and depth:
                if text.startswith("/*", j):
                    depth, j = depth + 1, j + 2
                elif text.startswith("*/", j):
                    depth, j = depth - 1, j + 2
                else:
                    j += 1
            out.append(text[i:j])
            i = j
            continue
        if c == "'":
            m = CHAR_LITERAL_RE.match(text, i)
            if m:
                out.append(m.group(0))
                i = m.end()
                continue
            out.append(c)
            i += 1
            continue
        if c == '"':
            # Detect a raw-string opening: optional 'b', then 'r', then
            # zero or more '#', then this quote.
            k = i - 1
            while k >= 0 and text[k] == "#":
                k -= 1
            hashes = i - 1 - k
            is_raw = False
            if k >= 0 and text[k] == "r":
                before = text[k - 1] if k >= 1 else ""
                if k >= 1 and before == "b" and not (k >= 2 and (text[k - 2].isalnum() or text[k - 2] == "_")):
                    is_raw = True  # br"
                elif not (before.isalnum() or before == "_"):
                    is_raw = True  # r"
            if is_raw:
                # Find the closing quote followed by the same hash count.
                j = i + 1
                while j < n:
                    if text[j] == '"' and text.startswith("#" * hashes, j + 1):
                        j = j + 1 + hashes
                        break
                    j += 1
                else:
                    j = n
                end = min(j, n)
                content = text[i + 1 : end - 1 - hashes] if end > i + 1 else ""
                new_content = _rebrand_text_segment(content)
                if new_content != content:
                    changed += 1
                out.append('"')
                out.append(new_content)
                out.append('"')
                out.append("#" * hashes)
                i = end
                continue
            # Normal (or b"...") string: escapes are processed.
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    break
                j += 1
            j = min(j + 1, n)
            content = text[i + 1 : j - 1] if j > i + 1 else ""
            new_content = _rebrand_text_segment(content)
            if new_content != content:
                changed += 1
            out.append('"')
            out.append(new_content)
            out.append('"')
            i = j
            continue
        out.append(c)
        i += 1
    return "".join(out), changed


# ------------------------------------------------------------ text sweep

TEXT_SWEEP_ROOTS = ["frame", "docs"]
TEXT_SWEEP_FILES = [
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CODE_OF_CONDUCT.md",
    "AGENTS.md",
]
TEXT_SWEEP_EXTS = {
    ".ts", ".svelte", ".js", ".mjs", ".json", ".html", ".css", ".md", ".yml",
    ".yaml", ".txt", ".plist", ".svg",
}
# Files whose whole content is replaced by identity templates later.
OVERWRITTEN_FILES = {
    "frame/public/zephium-text.svg",
    "frame/public/zephium-wordmark.svg",
}
# Internal code identifiers (Svelte components, JS helpers) that keep their
# upstream names: renaming them is a code refactor with no user-visible gain.
PROTECTED_IDENTIFIERS = [
    "ZephiumTile",
    "ZephiumMark",
    "AiZephiumRow",
    "isZephium",
]
EXCLUDED_PREFIXES = (
    "frame/node_modules/",
    "frame/dist",
    ".github/workflows/",
)


def sweep_plain_file(path: Path) -> int:
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, IsADirectoryError):
        return 0
    if "Zephium" not in text:
        return 0
    new_text = _rebrand_text_segment(text)
    if new_text != text:
        path.write_text(new_text, encoding="utf-8", newline="\n")
        return text.count("Zephium")
    return 0


def sweep_github_templates(repo: Path) -> int:
    """Sweep .github text files except .github/workflows (replaced later)."""
    count = 0
    gh = repo / ".github"
    if not gh.exists():
        return 0
    for p in sorted(gh.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in TEXT_SWEEP_EXTS:
            continue
        if p.relative_to(repo).as_posix().startswith(".github/workflows/"):
            continue
        count += sweep_plain_file(p)
    return count


def sweep_desktop_plists(repo: Path) -> int:
    count = 0
    for p in sorted((repo / "desktop").rglob("*.plist")):
        count += sweep_plain_file(p)
    return count


def rename_native_i18n_keys(repo: Path) -> int:
    """menu_text derives keys from English labels; rename the catalog keys
    that contain 'zephium' so they keep matching the swept labels."""
    count = 0
    messages = repo / "frame/messages"
    for p in sorted(messages.glob("*.json")):
        text = p.read_text(encoding="utf-8")
        new_text, n = NATIVE_KEY_RE.subn(r'"\1fafalium\2":', text)
        if n:
            p.write_text(new_text, encoding="utf-8", newline="\n")
            count += n
    return count


# -------------------------------------------------------- rust file sweep

def rust_files(repo: Path) -> list[Path]:
    """Rust sources whose string literals are swept: the desktop app plus the
    workspace crates, skipping QA-only files (probe/qualification/fixture/lab)
    whose exact protocol strings must stay verbatim."""
    skip_name = re.compile(r"(qualification|probe|fixture|lab)")
    targets: list[Path] = []
    targets.extend(sorted((repo / "desktop/src").rglob("*.rs")))
    for p in sorted((repo / "desktop").glob("*.rs")):  # build.rs, probe configs
        targets.append(p)
    tests = repo / "desktop/tests"
    if tests.exists():
        targets.extend(sorted(tests.rglob("*.rs")))
    crates = repo / "crates"
    if crates.exists():
        for p in sorted(crates.rglob("*.rs")):
            rel = p.relative_to(repo).as_posix()
            if rel.startswith("crates/zephium-terra-macos-probe/"):
                continue
            if skip_name.search(p.name):
                continue
            targets.append(p)
    xtask = repo / "xtask"
    if xtask.exists():
        for p in sorted(xtask.rglob("*.rs")):
            if skip_name.search(p.name):
                continue
            targets.append(p)
    return targets


def sweep_rust_files(repo: Path) -> int:
    changed_files = 0
    for p in rust_files(repo):
        text = p.read_text(encoding="utf-8")
        if "Zephium" not in text:
            continue
        new_text, n = sweep_rust_source(text)
        if new_text != text:
            p.write_text(new_text, encoding="utf-8", newline="\n")
            changed_files += 1
    return changed_files


# ------------------------------------------------------ identity files

def scripts_hash(repo: Path) -> str:
    h = hashlib.sha256()
    for name in ["rebrand.py", "generate_brand_assets.py", "import.sh"]:
        p = Path(__file__).parent / name
        if p.exists():
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def write_identity_files(repo: Path, upstream_sha: str) -> None:
    (repo / "README.md").write_text(FAFALIUM_README, encoding="utf-8", newline="\n")
    (repo / "frame/public/zephium-text.svg").write_text(
        ZEPHIUM_TEXT_SVG, encoding="utf-8", newline="\n"
    )
    (repo / "frame/public/zephium-wordmark.svg").write_text(
        ZEPHIUM_WORDMARK_SVG, encoding="utf-8", newline="\n"
    )
    marker = (
        f"source: {UPSTREAM_URL}\n"
        f"commit: {upstream_sha or 'unknown'}\n"
        "brand: Fafalium\n"
        "rebranded-by: scripts/fafalium/rebrand.py\n"
        f"scripts: {scripts_hash(repo)}\n"
    )
    (repo / ".fafalium-source").write_text(marker, encoding="utf-8", newline="\n")


# ---------------------------------------------------------- validation

def _read(repo: Path, rel: str) -> str:
    return (repo / rel).read_text(encoding="utf-8")


def _fail(problems: list[str], msg: str) -> None:
    problems.append(msg)


def menu_key(english: str) -> str:
    """Port of desktop/src/menu_text.rs key() (label -> i18n key)."""
    words = [w for w in re.split(r"[^A-Za-z0-9]+", english.replace("…", " more")) if w]
    return "native" + "".join("_" + w.lower() for w in words)


def validate(repo: Path) -> None:
    problems: list[str] = []

    # ---- tauri.conf.json (ports desktop/build.rs gates) ----
    conf = json.loads(_read(repo, "desktop/tauri.conf.json"))
    if conf.get("productName") != "Fafalium":
        _fail(problems, "tauri.conf productName must be Fafalium")
    if conf.get("identifier") != "app.zephium":
        _fail(problems, "tauri.conf identifier must stay app.zephium (build.rs gate)")
    if conf["app"]["windows"][0]["title"] != "Fafalium":
        _fail(problems, "tauri.conf window title")
    if conf["bundle"].get("publisher") != "Fafalium":
        _fail(problems, "tauri.conf publisher")
    if conf["bundle"].get("license") != "MPL-2.0 AND CC-BY-SA-3.0 AND GPL-3.0-only":
        _fail(problems, "tauri.conf bundle.license must stay the upstream triple license")
    res = conf["bundle"].get("resources", {})
    if res.get("../LICENSE") != "licenses/Fafalium-MPL-2.0.txt":
        _fail(problems, "tauri.conf resources ../LICENSE mapping")
    for key in ("img-src",):
        csp = conf["app"]["security"]["csp"][key]
        if "zephium-media:" not in csp or "zephium-preview:" not in csp:
            _fail(problems, "CSP must keep the zephium-media/zephium-preview schemes")
    if conf["plugins"]["updater"]["endpoints"] != [
        f"{FAFALIUM_REPO_URL}/releases/latest/download/latest.json"
    ]:
        _fail(problems, "updater endpoint must point at the Fafalium releases")
    if "pubkey" not in conf["plugins"]["updater"]:
        _fail(problems, "updater pubkey must stay")
    for icon in conf["bundle"]["icon"]:
        if not (repo / "desktop" / icon).exists():
            _fail(problems, f"bundled icon missing: desktop/{icon}")

    # ---- platform overlays ----
    wconf = json.loads(_read(repo, "desktop/tauri.windows.conf.json"))
    if wconf["app"]["windows"][0]["title"] != "Fafalium":
        _fail(problems, "windows overlay title")
    nsis = wconf["bundle"]["windows"]["nsis"]
    for rel in [nsis["installerHooks"], nsis["headerImage"], nsis["sidebarImage"]]:
        if not (repo / "desktop" / rel).exists():
            _fail(problems, f"nsis asset missing: {rel}")
    lconf = json.loads(_read(repo, "desktop/tauri.linux.conf.json"))
    if lconf.get("productName") != "app.zephium":
        _fail(problems, "linux overlay productName must stay app.zephium (build.rs gate)")
    if lconf["app"]["windows"][0]["title"] != "Fafalium":
        _fail(problems, "linux overlay title")
    if lconf["bundle"]["linux"]["deb"]["desktopTemplate"] != "linux/zephium.desktop.hbs":
        _fail(problems, "linux desktop template path must stay")
    dconf = json.loads(_read(repo, "desktop/tauri.dev.conf.json"))
    if dconf.get("identifier") != "app.zephium.dev" or dconf.get("productName") != "Fafalium Dev":
        _fail(problems, "dev overlay identity")

    # ---- build.rs pairs ----
    build_rs = _read(repo, "desktop/build.rs")
    if '("../LICENSE", "licenses/Fafalium-MPL-2.0.txt")' not in build_rs:
        _fail(problems, "build.rs license bundle name")
    if "Zephium-MPL-2.0.txt" in build_rs:
        _fail(problems, "build.rs old license name still present")
    if '"Name=Fafalium",' not in build_rs:
        _fail(problems, "build.rs desktop-template expectation")
    # QA identities must stay untouched.
    for qa in [
        '"app.zephium"',
        '"app.zephium.dev"',
        "app.zephium.protection-qa",
        "app.zephium.files-integration-qa",
        "app.zephium.work-integration",
        "app.zephium.resources-qa",
        "Zephium Protection QA",
        "Zephium Files Integration QA",
        "Zephium Work Integration",
        "Zephium Resources QA",
        "Zephium Extensions QA",
        "linux/zephium.desktop.hbs",
    ]:
        if qa not in build_rs:
            _fail(problems, f"build.rs QA/internal identity lost: {qa}")

    # ---- desktop template (ports validate_linux_desktop_template) ----
    template = _read(repo, "desktop/linux/zephium.desktop.hbs")
    for exact in [
        "Exec={{exec}} %U",
        "StartupWMClass=app.zephium",
        "Icon={{icon}}",
        "Name=Fafalium",
        "Terminal=false",
        "Type=Application",
    ]:
        if len([l for l in template.splitlines() if l == exact]) != 1:
            _fail(problems, f"desktop template must contain exactly one `{exact}`")
    if "Name=Zephium" in template:
        _fail(problems, "desktop template still says Name=Zephium")
    if "Name={{name}}" in template:
        _fail(problems, "desktop template must not expose productName")

    # ---- Rust-side display strings ----
    probe = _read(repo, "desktop/src/favicon_probe.rs")
    if '"Fafalium-Agent-Browser/0.1"' not in probe:
        _fail(problems, "favicon probe UA")
    help_rs = _read(repo, "desktop/src/help.rs")
    if FAFALIUM_ISSUES_URL not in help_rs:
        _fail(problems, "help menu issues URL")
    if "https://zephium.app/docs" not in help_rs:
        _fail(problems, "help menu docs link must stay (attribution)")
    alert = _read(repo, "desktop/src/startup_alert.rs")
    if FAFALIUM_ISSUES_URL not in alert:
        _fail(problems, "startup alert issues URL")
    lib_rs = _read(repo, "desktop/src/lib.rs")
    for needle in [
        'label("Quit Fafalium")',
        'label("About Fafalium")',
        'label("Fafalium")',
        'title("Fafalium")',
        '"Fafalium did not finish starting',
        '"Recover Fafalium startup"',
    ]:
        if needle not in lib_rs:
            _fail(problems, f"lib.rs native string missing: {needle}")
    for needle in ['label("Zephium', 'title("Zephium', '"Zephium ']:
        if needle in lib_rs:
            _fail(problems, f"lib.rs still has a Zephium display string: {needle}")
    updates_rs = _read(repo, "desktop/src/updates.rs")
    if 'label("Fafalium update postponed")' not in updates_rs:
        _fail(problems, "updates dialog title")
    if 'identifier == "app.zephium"' not in updates_rs:
        _fail(problems, "updates supported_identity gate must stay app.zephium")
    if "native_fafalium_update_postponed" not in _read(repo, "desktop/src/menu_text.rs"):
        _fail(problems, "menu_text renamed key list")

    # ---- default browser registration ----
    dbw = _read(repo, "desktop/src/default_browser/windows.rs")
    if 'Registration::for_product("Fafalium")' not in dbw:
        _fail(problems, "default-browser registration product name")
    if '"" => "Fafalium".to_owned()' not in dbw:
        _fail(problems, "default-browser fallback name")
    if 'starts_with("FafaliumDev.")' not in dbw:
        _fail(problems, "default-browser derived-id test prefix")

    # ---- i18n catalogs ----
    labels = [
        "Fafalium",
        "Quit Fafalium",
        "About Fafalium",
        "Hide Fafalium",
        "Fafalium Help",
        "Ask Fafalium",
        "Open Mini Window in Fafalium",
        "Fafalium update postponed",
    ]
    expected_keys = {menu_key(l) for l in labels}
    messages = repo / "frame/messages"
    locales = sorted(p.stem for p in messages.glob("*.json"))
    if len(locales) != 13 or "en" not in locales or "ja" not in locales:
        _fail(problems, f"unexpected locale set: {locales}")
    for p in sorted(messages.glob("*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        for key in expected_keys:
            if not data.get(key):
                _fail(problems, f"{p.name} lacks renamed key {key}")
        for key in data:
            if key.startswith("native_") and "zephium" in key:
                _fail(problems, f"{p.name} still has native_*zephium* key {key}")
    en = json.loads((messages / "en.json").read_text(encoding="utf-8"))
    for label in labels:
        if en.get(menu_key(label)) != label:
            _fail(problems, f"en.json label/key mismatch for {label!r}")
    for needle in ["Sign in to Fafalium", "About Fafalium", "Fafalium AI"]:
        if needle not in json.dumps(en, ensure_ascii=False):
            _fail(problems, f"en.json missing swept string: {needle}")
    ja = (messages / "ja.json").read_text(encoding="utf-8")
    if "Fafalium" not in ja:
        _fail(problems, "ja.json not swept")

    # ---- html titles ----
    for f in ["browser", "mini", "onboarding", "panel"]:
        html = _read(repo, f"frame/{f}.html")
        if "<title>Fafalium</title>" not in html:
            _fail(problems, f"frame/{f}.html title")

    # ---- frame / docs / root audits: no stray brand text at all ----
    def stray_text(path: Path) -> int:
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, IsADirectoryError):
            return 0
        guarded = text.replace(UPSTREAM_RAW, "\x00")
        for value in PROTECTED_VALUES:
            guarded = guarded.replace(value, "\x00")
        for ident in PROTECTED_IDENTIFIERS:
            guarded = guarded.replace(ident, "\x00")
        return guarded.count("Zephium")

    for root_rel in TEXT_SWEEP_ROOTS:
        root = repo / root_rel
        for p in root.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in TEXT_SWEEP_EXTS:
                continue
            rel = p.relative_to(repo).as_posix()
            if rel in OVERWRITTEN_FILES or rel.startswith(EXCLUDED_PREFIXES):
                continue
            s = stray_text(p)
            if s:
                _fail(problems, f"{rel}: {s} Zephium left outside protected refs")
    for rel in TEXT_SWEEP_FILES:
        p = repo / rel
        if p.exists():
            s = stray_text(p)
            if s:
                _fail(problems, f"{rel}: {s} Zephium left")
    gh = repo / ".github"
    for p in gh.rglob("*") if gh.exists() else []:
        if p.is_file() and p.suffix.lower() in TEXT_SWEEP_EXTS:
            rel = p.relative_to(repo).as_posix()
            if rel.startswith(".github/workflows/"):
                continue
            s = stray_text(p)
            if s:
                _fail(problems, f"{rel}: {s} Zephium left")

    # ---- Rust string-literal audit ----
    for p in rust_files(repo):
        text = p.read_text(encoding="utf-8")
        if "Zephium" not in text:
            continue
        swept, _ = sweep_rust_source(text)
        # swept == text means nothing more would change: any remaining
        # occurrence sits in comments or protected values, which is intended.
        if swept != text:
            _fail(problems, f"{p.relative_to(repo).as_posix()}: unswept Zephium in string literals")

    # ---- crates: user-visible strings in the core ----
    commands_rs = _read(repo, "crates/zephium-core/src/commands.rs")
    if '"Ask Fafalium"' not in commands_rs:
        _fail(problems, "commands.rs REGISTRY title 'Ask Fafalium'")
    if '"Open Mini Window in Fafalium"' not in commands_rs:
        _fail(problems, "commands.rs REGISTRY title 'Open Mini Window in Fafalium'")
    if '"Zephium"' in commands_rs:
        _fail(problems, "commands.rs still has a Zephium title")
    transport = _read(repo, "crates/zephium-agentic/src/provider_transport.rs")
    if '"Fafalium-Agent-Browser/0.1"' not in transport:
        _fail(problems, "agentic provider transport UA")
    reader = _read(repo, "crates/zephium-public-fetch/src/reader.rs")
    if '"Fafalium-Agent-Browser/0.1"' not in reader:
        _fail(problems, "public-fetch UA")
    theme_rs = _read(repo, "crates/zephium-core/src/theme.rs")
    if 'name: "Fafalium"' not in theme_rs:
        _fail(problems, "default theme display name")

    # ---- internal contracts must be untouched ----
    vault = _read(repo, "crates/zephium-account/src/vault.rs")
    if '"app.zephium.account"' not in vault:
        _fail(problems, "vault service string must stay untouched")
    engine_media = _read(repo, "desktop/src/media.rs")
    if "zephium-media:" not in engine_media:
        _fail(problems, "media scheme must stay")
    if '"app.fafalium"' in json.dumps(conf) or "app.fafalium" in _read(repo, ".github/ISSUE_TEMPLATE/bug_report.yml"):
        _fail(problems, "app.fafalium must not appear (identifier stays app.zephium)")
    pkg = json.loads(_read(repo, "package.json"))
    if pkg.get("name") != "zephium" or pkg.get("packageManager") != "pnpm@11.17.0":
        _fail(problems, "root package identity must stay (lockfile compatibility)")
    dpkg = json.loads(_read(repo, "desktop/package.json"))
    if dpkg.get("name") != "@zephium/desktop":
        _fail(problems, "desktop package name must stay (lockfile compatibility)")

    # ---- links and no mixed-brand URLs ----
    links = _read(repo, "frame/src/features/settings/lib/links.ts")
    if FAFALIUM_REPO_URL not in links or "zephium.app" not in links:
        _fail(problems, "About links: Fafalium repo + zephium.app attribution")
    present = _read(repo, "frame/src/features/updates/lib/present.ts")
    if f"{FAFALIUM_REPO_URL}/issues/new" not in present:
        _fail(problems, "bug-report URL")
    for p in [repo / "frame/src", repo / "docs", repo / "desktop/src"]:
        for q in p.rglob("*") if p.exists() else []:
            if q.is_file() and q.suffix.lower() in TEXT_SWEEP_EXTS | {".rs"}:
                t = q.read_text(errors="replace")
                if "zephium-browser/Fafalium" in t or "ykrHositukir/Zephium" in t:
                    _fail(problems, f"mixed-brand URL in {q.relative_to(repo).as_posix()}")

    # ---- isZephium recognizes both the legacy and the new brand ----
    mark_svelte = _read(repo, "frame/src/features/work/components/objects/ZephiumMark.svelte")
    if "/^(zephium|fafalium)\\b/iu" not in mark_svelte:
        _fail(problems, "isZephium must match both zephium* and fafalium* names")

    # ---- README identity ----
    readme = _read(repo, "README.md")
    if "Fafalium" not in readme or UPSTREAM_URL not in readme:
        _fail(problems, "README identity/attribution")

    if problems:
        for pr in problems:
            print(f"[rebrand][FAIL] {pr}", file=sys.stderr)
        raise SystemExit(1)
    print("[rebrand] validation passed")


# ------------------------------------------------------------------ main

def apply_exact_edits(repo: Path) -> int:
    changed = 0
    for rel, pairs in EXACT_EDITS:
        p = repo / rel
        if not p.exists():
            raise SystemExit(f"[rebrand] expected file is missing: {rel}")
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".", help="path to the Zephium checkout")
    ap.add_argument("--upstream-sha", default="", help="imported upstream commit")
    args = ap.parse_args()
    repo = Path(args.repo).resolve()
    if not (repo / "desktop/tauri.conf.json").exists():
        raise SystemExit(f"[rebrand] not a Zephium checkout: {repo}")

    exact = apply_exact_edits(repo)
    rust_files_changed = sweep_rust_files(repo)
    plain = 0
    for root_rel in TEXT_SWEEP_ROOTS:
        root = repo / root_rel
        for p in root.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in TEXT_SWEEP_EXTS:
                continue
            rel = p.relative_to(repo).as_posix()
            if rel in OVERWRITTEN_FILES or rel.startswith(EXCLUDED_PREFIXES):
                continue
            plain += sweep_plain_file(p)
    for rel in TEXT_SWEEP_FILES:
        p = repo / rel
        if p.exists():
            plain += sweep_plain_file(p)
    plain += sweep_github_templates(repo)
    plain += sweep_desktop_plists(repo)
    keys = rename_native_i18n_keys(repo)
    write_identity_files(repo, args.upstream_sha)

    print(f"[rebrand] exact edits applied: {exact}")
    print(f"[rebrand] rust files rebranded: {rust_files_changed}")
    print(f"[rebrand] plain-text occurrences rebranded: {plain}")
    print(f"[rebrand] native i18n keys renamed: {keys}")
    validate(repo)


if __name__ == "__main__":
    main()
