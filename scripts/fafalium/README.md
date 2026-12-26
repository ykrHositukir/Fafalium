# Fafalium seed scripts

- `rebrand.py` — brings a Zephium checkout to the fork's whole self: it
  resets the checkout to the pinned upstream commit, fetches the Fafalium
  patch from the patch site, proves it by its SHA-256, applies it, and
  validates the browser's own marks (the version line, the agent, the
  translator's page branch, the board's figures — a build that loses any of
  them stops).
- `generate_brand_assets.py` — deterministically regenerates every Fafalium
  brand asset (icons, .ico/.icns, NSIS installer art) using PIL only.
- `discord_announce.py` — the update bot: when a release is published, it
  posts the version, the changelog's own bullets and the link to the
  project's Discord channel. One plain POST to Discord's API; no third
  party, no AI, nothing interactive.

All three are executed from the repository's workflows on GitHub Actions:

- **fafalium-bootstrap.yml** — the build: it checks out upstream Zephium,
  imports the patch through `rebrand.py`, regenerates the brand assets,
  builds `Fafalium-Setup-x64.exe`, and publishes it as a real release whose
  notes are the changelog's own section for that version. Runs when the
  pipeline changes (a patch pin moving is a release) and by hand.
- **discord-announce.yml** — the channel's word: fires when a release is
  published and runs the announce bot.
