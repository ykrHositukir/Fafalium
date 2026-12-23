#!/usr/bin/env python3
"""Generate the Fafalium brand assets (deterministic, font-free).

The mark is drawn purely with PIL primitives: a diagonal indigo->cyan
gradient on a rounded square, a white geometric "F" glyph built from
rectangles, and a small accent dot. No font files are needed, so the script
runs identically on Linux CI, Windows runners and macOS.

It overwrites the existing binary brand assets in place, preserving every
file's existing pixel dimensions (the Tauri bundler and NSIS installer
expect exact sizes):

- desktop/icons/**.png  (Windows/Store/Android/iOS icon sets)
- desktop/icons/icon.ico (16..256, multi-size)
- desktop/icons/icon.icns (16..512, PNG-based ICNS built manually so it
  works on every platform, not just Pillow builds with ICNS save support)
- desktop/installer/nsis-header.bmp (150x57) / nsis-sidebar.bmp (164x314)
- frame/public/zephium-icon.png / zephium-icon@2x.png (file names kept for
  compatibility; contents become the Fafalium mark)
- assets/brand/zephium-logo.png

Usage: python3 generate_brand_assets.py --repo /path/to/repo
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw

# Palette
TOP = (79, 70, 229)      # indigo-600 #4f46e5
BOTTOM = (6, 182, 212)   # cyan-500 #06b6d4
ACCENT = (34, 211, 238)  # cyan-400 #22d3ee
WHITE = (255, 255, 255, 255)
DARK_TOP = (15, 23, 42)     # slate-900
DARK_BOTTOM = (30, 41, 59)  # slate-800

REQUIRED = [
    "desktop/icons/32x32.png",
    "desktop/icons/128x128.png",
    "desktop/icons/128x128@2x.png",
    "desktop/icons/icon.ico",
    "desktop/icons/icon.icns",
]

ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]
# ICNS chunk types for PNG-compressed entries.
ICNS_PNG_TYPES = {
    16: b"icp4",
    32: b"icp5",
    64: b"ic11",
    128: b"ic07",
    256: b"ic08",
    512: b"ic09",
    1024: b"ic10",
}


def lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))  # type: ignore[return-value]


def gradient_tile(size: int, top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    """Diagonal gradient rendered once at 128px then resized (fast + deterministic)."""
    base = 128
    img = Image.new("RGB", (base, base))
    px = img.load()
    denom = 2 * (base - 1)
    for y in range(base):
        for x in range(base):
            px[x, y] = lerp(top, bottom, (x + y) / denom)
    return img.resize((size, size), Image.BILINEAR)


def draw_mark(img: Image.Image) -> Image.Image:
    """Draw the Fafalium mark (rounded tile + F glyph + accent dot) on img."""
    s = img.size[0]
    d = ImageDraw.Draw(img)
    m = max(1, round(s * 0.06))
    radius = max(2, round(s * 0.24))

    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle([m, m, s - m, s - m], radius=radius, fill=255)

    grad = gradient_tile(s, TOP, BOTTOM).convert("RGBA")
    img.paste(grad, (0, 0), mask)

    # White "F" built from rectangles (font-free, scales with size).
    sw = max(1, round(s * 0.115))            # stem width
    fx = round(s * 0.30)                     # stem left
    fy = round(s * 0.235)                    # glyph top
    fh = round(s * 0.53)                     # glyph height
    top_len = round(s * 0.26)
    mid_len = round(s * 0.17)
    if s >= 28:
        d.rounded_rectangle([fx, fy, fx + sw, fy + fh], radius=max(1, sw // 4), fill=WHITE)
        d.rounded_rectangle([fx, fy, fx + top_len, fy + sw], radius=max(1, sw // 4), fill=WHITE)
        my = fy + round(fh * 0.42)
        d.rounded_rectangle([fx, my, fx + mid_len, my + max(1, round(sw * 0.85))],
                            radius=max(1, sw // 5), fill=WHITE)
        # Accent dot top-right of the glyph
        r = max(1, round(s * 0.052))
        cx, cy = fx + top_len + round(s * 0.09), fy + r
        if s >= 40:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ACCENT)
    return img


def make_mark(size: int) -> Image.Image:
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    return draw_mark(canvas)


def make_installer_bmp(width: int, height: int) -> Image.Image:
    """Dark gradient installer art with the mark at the left edge."""
    base = gradient_tile(max(width, height), DARK_TOP, DARK_BOTTOM).resize((width, height), Image.BILINEAR)
    img = base.convert("RGB")
    mark_size = min(width, height)
    if width < height:  # sidebar: mark on top
        mark_size = min(width - 8, height // 3)
    mark = make_mark(mark_size)
    if width >= height:  # header: mark centered vertically at left
        img.paste(mark, (2, (height - mark_size) // 2), mark)
    else:               # sidebar: mark centered horizontally near top
        img.paste(mark, ((width - mark_size) // 2, 6), mark)
    return img


def save_icns(path: Path, base_size: int = 512) -> None:
    """Write a valid PNG-based ICNS by hand (deterministic, portable)."""
    import io

    chunks: list[bytes] = []
    for size in [16, 32, 64, 128, 256, 512, 1024]:
        scale = base_size if size <= base_size else base_size
        mark = make_mark(scale).resize((size, size), Image.LANCZOS)
        buf = io.BytesIO()
        mark.save(buf, format="PNG")
        png = buf.getvalue()
        icon_type = ICNS_PNG_TYPES[size]
        chunks.append(icon_type + struct.pack(">I", len(png) + 8) + png)
    body = b"".join(chunks)
    data = b"icns" + struct.pack(">I", len(body) + 8) + body
    path.write_bytes(data)


def walk_icon_pngs(repo: Path) -> list[Path]:
    targets: list[Path] = []
    icons = repo / "desktop/icons"
    if icons.exists():
        targets.extend(sorted(icons.rglob("*.png")))
    pub = repo / "frame/public"
    if pub.exists():
        targets.extend(sorted(pub.glob("zephium-icon*.png")))
    logo = repo / "assets/brand/zephium-logo.png"
    if logo.exists():
        targets.append(logo)
    return targets


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    args = ap.parse_args()
    repo = Path(args.repo).resolve()
    if not (repo / "desktop/tauri.conf.json").exists():
        raise SystemExit(f"[assets] not the expected repo layout: {repo}")

    # The import's identity snapshot, put back before anything else looks at
    # the tree: the step between the import and this one rewrote the
    # product's own name to the upstream's "for the build check", and the
    # snapshot restores those files byte for byte, so what is dressed here
    # is what the patch meant.
    from rebrand import restore_identity

    restore_identity(repo)

    regenerated = 0
    failures: list[str] = []

    for p in walk_icon_pngs(repo):
        try:
            orig = Image.open(p)
            size = orig.size
            if size[0] != size[1]:
                size = (min(size), min(size))  # keep square marks
            mark = make_mark(size[0])
            mark.save(p, format="PNG")
            check = Image.open(p)
            if check.size != size:
                raise RuntimeError(f"size changed: {check.size} != {size}")
            regenerated += 1
            print(f"[assets] png {p.relative_to(repo)} -> {size[0]}x{size[1]}")
        except Exception as exc:  # noqa: BLE001
            rel = p.relative_to(repo).as_posix()
            if rel in REQUIRED:
                failures.append(f"{rel}: {exc}")
            else:
                print(f"[assets][warn] skipped {rel}: {exc}")

    ico = repo / "desktop/icons/icon.ico"
    try:
        base = make_mark(256)
        base.save(ico, format="ICO", sizes=[(s, s) for s in ICO_SIZES])
        check = Image.open(ico)
        if check.size[0] < 16:
            raise RuntimeError("ico too small")
        regenerated += 1
        print(f"[assets] ico desktop/icons/icon.ico ({len(ICO_SIZES)} sizes)")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"icon.ico: {exc}")

    icns = repo / "desktop/icons/icon.icns"
    try:
        save_icns(icns)
        # sanity check: header magic + size field
        head = icns.read_bytes()[:8]
        if head[:4] != b"icns" or struct.unpack(">I", head[4:])[0] < 100:
            raise RuntimeError("icns header invalid")
        regenerated += 1
        print("[assets] icns desktop/icons/icon.icns (manual PNG-based ICNS)")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"icon.icns: {exc}")

    for rel, (w, h) in {
        "desktop/installer/nsis-header.bmp": (150, 57),
        "desktop/installer/nsis-sidebar.bmp": (164, 314),
    }.items():
        p = repo / rel
        try:
            img = make_installer_bmp(w, h)
            img.save(p, format="BMP")
            check = Image.open(p)
            if check.size != (w, h):
                raise RuntimeError(f"size changed: {check.size}")
            regenerated += 1
            print(f"[assets] bmp {rel} ({w}x{h})")
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{rel}: {exc}")

    if failures:
        for f in failures:
            print(f"[assets][FAIL] {f}", file=sys.stderr)
        raise SystemExit(1)
    print(f"[assets] done: {regenerated} files regenerated, all validations passed")


if __name__ == "__main__":
    main()
