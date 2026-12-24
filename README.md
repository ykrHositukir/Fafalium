# Fafalium

<p align="center">
  <img src="https://fafalium-patch-hn54.zai-ai.site/img/01-start-pixel-light.png" alt="Fafalium start page — the sunset lake and the mountain, light theme" width="720">
</p>

**Fafalium** is a browser of one's own: Tauri 2 + Wry over the platform's
native webview, carrying Fafalium's own cabin work. Its own name, its own
features, its own evening sky — and a privacy backbone that keeps every
page's trackers out.

[![bootstrap](https://github.com/ykrHositukir/Fafalium/actions/workflows/fafalium-bootstrap.yml/badge.svg)](https://github.com/ykrHositukir/Fafalium/actions/workflows/fafalium-bootstrap.yml)

## ✨ What Fafalium adds

<table>
<tr><td width="50%">

### 🌄 A start page that is a place
The new tab is not a blank sheet — it is a hand-drawn pixel landscape: a
sunset lake, the mountain with its snow, a sun that rides the horizon all
day, water that carries its own light. Snow falls over it in winter,
cherry blossoms in spring, fireworks in summer, maple leaves in autumn —
and the browser introduces itself with its own launch movie the first
window of every session.

</td><td width="50%">

### 🤖 The Hoshikun agent
A prompt panel beside Translate in the top-left shelf (Ctrl+Shift+A). Write
what you want done; simple requests run locally, everything else becomes a
self-contained Python script the agent composes, runs, streams and cleans up
after. No API key — sign in once through the agent's own window, on the
service's own login page.

</td></tr>
<tr><td width="50%">

### 🔎 Hoshikun(GPT) search
The agent's own search engine, in the engine menu beside Google and the
rest. Ask from the launcher; the answer arrives as a page of the browser's
own — a real results page with sites, titles and a line about each, in the
shape a search page has always had. Nothing about the machinery behind it
is ever shown.

</td><td width="50%">

### 🗂 Tabs wherever you keep them
Settings → Tabs → the shape the list takes: the sidebar's column, a slim
strip pinned beside the page (favicons collapsed, titles on hover), or a
classic bar along the top of the window — the pages step below it and the
column waits at the window's edge. One switch, every feature in reach of
every shape.

</td></tr>
</table>

**And the rest of the cabin work:** the start page's widgets and their
sizes as a real settings page; a board of twenty-plus widgets with fonts,
colours and two skins; the kept sites' edges — a colour of your choosing or
a travelling rainbow, washed as thin as you like; a music HUD that rides
over the page behind when something plays in the background; backup
schedule, archive list, restore and export; translate settings; extension
search; the Solar icon set across every button; a motion kit of rises,
springs and glow rings; a version line of its own (`0.1.x`).

## 📸 A look around

| | |
|---|---|
| ![Start page, dark](https://fafalium-patch-hn54.zai-ai.site/img/02-start-pixel-dark.png) | ![Engine menu](https://fafalium-patch-hn54.zai-ai.site/img/03-engine-menu.png) |
| *The same evening in the dark dress* | *The engine menu, Hoshikun(GPT) among its own* |
| ![Hoshikun(GPT) search](https://fafalium-patch-hn54.zai-ai.site/img/04-hoshikun-search.png) | ![The Hoshikun agent](https://fafalium-patch-hn54.zai-ai.site/img/09-hoshikun-agent.png) |
| *The agent's search, as a results page* | *The agent's own panel* |
| ![Backup settings](https://fafalium-patch-hn54.zai-ai.site/img/06-settings-backup.png) | ![Vertical tabs](https://fafalium-patch-hn54.zai-ai.site/img/08-vertical-tabs.png) |
| *Backup schedule and archive* | *Every tab beside the page* |

## 📥 Downloads

- **Releases** — the draft `vX.Y.Z` releases hold `Fafalium-Setup-x64.exe`
  (Windows 11 x64, NSIS, unsigned) with its SHA-256 beside it:
  [releases](https://github.com/ykrHositukir/Fafalium/releases)

Installers are unsigned while code signing is arranged; Windows SmartScreen
will ask before the first run.

## 🛠 How it is built

The whole browser — every feature, fix and addition — lives in one patch,
written against a pinned commit of the engine's upstream source. The
bootstrap workflow checks out that source, resets it to the pin
(`ce4a2e38`, so a moving upstream can never surprise a build), fetches the
patch, proves it by SHA-256, applies it, and validates the browser's own
marks. What stands there is the Fafalium source; the build that follows
ships it.

The build itself is wrapped so that a failure is never a mystery: the
frontend build and the release compile each report into the check run's own
annotations, with the compiler's error lines, when the log is too large to
show.

```bash
# build the same tree by hand
git clone https://github.com/zephium-browser/Zephium && cd Zephium
git checkout ce4a2e38
curl -O https://fafalium-patch-hn54.zai-ai.site/fafalium.patch
git apply fafalium.patch
pnpm install
pnpm --dir frame run build      # the interface
pnpm --dir desktop tauri build --bundles nsis   # the installer
```

## 🧭 Where the browser's marks live

| Mark | Where |
|---|---|
| Version line `0.1.5` | `desktop/Cargo.toml` |
| The agent | `desktop/src/hoshikun.rs`, `frame/src/features/tools/…/HoshikunView.svelte` |
| The agent's engine | `frame/src/features/hoshikun-search/`, `crates/zephium-core/src/search.rs` |
| The sunset start page | `frame/src/shared/pixel/`, `frame/src/features/newtab/` |
| The seasons over it | `frame/src/features/newtab/components/Season.svelte` |
| The launch movie | `frame/src/shared/ui/Splash/SplashMovie.svelte` |
| Vertical tabs · the top bar | `frame/src/features/tabs/components/VerticalTabs.svelte`, `…/TopTabs.svelte` |
| The icon set | `frame/src/shared/ui/Icon/d2-icons.ts` |
| The motion kit | `frame/src/styles/motion-kit.css` |
| Backup & widget settings | `frame/src/features/settings/components/sections/` |

Licensing and source provenance live in `NOTICE.md` inside the source tree.
