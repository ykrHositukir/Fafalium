# Build marker

2026-12-30 (evening) — re-trigger the bootstrap so the one-shot beta
publisher runs: the previous push did not start a run. The publisher
publishes the newest 0.3.0-pre.3 draft as v0.3.0-beta, attaches
fafalium.patch + PATCH.sha, cleans the leftover drafts, and restores this
repository's real rebrand.py. This file only triggers the workflow; the
pipeline does not read it.
