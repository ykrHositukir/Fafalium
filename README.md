# Fafalium

A browser of one's own: Zephium's engine room — Tauri 2 + Wry over the
platform's native webview — carrying Fafalium's own cabin work. The whole
source lives on this repository's **`source` branch**: the pinned upstream
commit plus the Fafalium patch, which carries every fork feature, fix and
addition. The pipeline tests that source and builds the installers from it.

[![bootstrap](https://github.com/ykrHositukir/Fafalium/actions/workflows/fafalium-bootstrap.yml/badge.svg)](https://github.com/ykrHositukir/Fafalium/actions/workflows/fafalium-bootstrap.yml)
[![nightly](https://github.com/ykrHositukir/Fafalium/actions/workflows/fafalium-nightly.yml/badge.svg)](https://github.com/ykrHositukir/Fafalium/actions/workflows/fafalium-nightly.yml)

## Downloads

- **Releases** — the draft `vX.Y.Z` releases hold `Fafalium-Setup-x64.exe`
  (Windows 11 x64, NSIS, unsigned): [releases](https://github.com/ykrHositukir/Fafalium/releases)
- **Nightly** — a rolling pre-release built daily: [nightly](https://github.com/ykrHositukir/Fafalium/releases/tag/nightly)
- **macOS DMG** — each bootstrap run uploads `Fafalium-macOS` as a build artifact
- **UI screenshots** — every component-test run publishes `fafalium-ui-screenshots`
  with the real rendered interface

Installers are unsigned while code signing is arranged; Windows SmartScreen
will ask before the first run.

## What the fork adds on top of upstream

- **The Hoshikun agent** — a prompt panel beside Translate in the top-left
  shelf. Write a task; simple requests (opening a site, running a search)
  are honored locally, and everything else becomes a self-contained Python
  script: the agent composes one fixed instruction around the task, drives a
  hidden, isolated browser session to generate the script, saves it, runs it,
  streams its output, and deletes the conversation when it is done. No API
  key; sign in once with Google through the agent's own window.
- **Vertical tabs** — Settings → Tabs → Tab list can pin every open tab as a
  slim strip beside the page, in any sidebar mood.
- **Widget and backup settings** — the start page's sixteen widgets and their
  sizes, and the backup schedule, archive list, restore and export, all as
  real settings pages.
- **Translate settings** — engine endpoint and key, source and target
  languages, on the page that used to be a placeholder. Page translation is
  a right-click away.
- **Extension search** — the extension manager searches installed add-ons and
  opens the Chrome Web Store's own search for anything else.
- **Engine line in About** — the WebView2 runtime version the pages run on,
  with the road to its update.
- A version line of its own (`0.1.x`), rebranded issue templates, and
  upstream's community links labeled as theirs.

## How it is built

The first bootstrap run imports the source: it checks out upstream Zephium at
the commit the Fafalium patch is written against (`ce4a2e38`, pinned, so a
moving upstream can never surprise a build), fetches the patch, proves it by
SHA-256, applies it, and pushes the result as the `source` branch. From then
on the repository is self-contained: every later run — tests, builds,
nightlies — reads the `source` branch alone.

The test ladder every change climbs: typecheck, lint, styles and unit tests
(the frame's whole `check`), the real-browser component suite with its
screenshots, and the Rust workspace — `cargo check`, the core and IPC crate
tests, and the Hoshikun agent's own units.

To move to a newer upstream: import the new tree, re-apply your changes, and
regenerate the patch against the new commit. A patch that does not apply
cleanly fails the import loudly, never silently.

## Building by hand

```bash
git clone --branch source https://github.com/ykrHositukir/Fafalium
cd Fafalium
pnpm install
pnpm --dir frame run check        # typecheck, lint, unit tests
pnpm --dir desktop tauri build    # the app
```

## Acknowledgements

Fafalium is a rebrand and extension of [Zephium](https://github.com/zephium-browser/Zephium)
(MPL-2.0), which does the heavy lifting: the engine, the Work canvas, the
blocker, the widget board. The account system this build rides on is the
upstream's own service. Everything here exists because that foundation does.
