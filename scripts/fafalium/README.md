# Fafalium seed scripts

- `rebrand.py` — applies the Fafalium brand identity to a Zephium checkout
  (identity-only changes; internal contracts stay untouched) and validates
  the result.
- `generate_brand_assets.py` — deterministically regenerates every Fafalium
  brand asset (icons, .ico/.icns, NSIS installer art) using PIL only.

Both are executed by the **Fafalium bootstrap** workflow
(`.github/workflows/fafalium-bootstrap.yml`) on GitHub Actions: it imports
the upstream Zephium source, applies the rebrand, pushes the baseline to
`main`, and builds `Fafalium-Setup-x64.exe`.
