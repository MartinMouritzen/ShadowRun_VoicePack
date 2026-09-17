#!/usr/bin/env python3
"""Build the Dragonfall Nexus header and gallery card from local Steam artwork."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = Path(
    "/mnt/c/Program Files (x86)/Steam/appcache/librarycache/300550/library_hero.jpg"
)
DEFAULT_FONT = Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf")
ORANGE = "#F6A623"
WHITE = "#E9EEF2"
MUTED = "#AAB4C0"


def cover(source: Image.Image, size: tuple[int, int], *, x_anchor: float = 0.5) -> Image.Image:
    """Resize and crop like CSS background-size: cover, with a horizontal focal anchor."""
    width, height = size
    scale = max(width / source.width, height / source.height)
    resized = source.resize(
        (round(source.width * scale), round(source.height * scale)), Image.Resampling.LANCZOS
    )
    left = round((resized.width - width) * x_anchor)
    top = (resized.height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def font(size: int) -> ImageFont.FreeTypeFont:
    if not DEFAULT_FONT.exists():
        raise FileNotFoundError(f"required font not found: {DEFAULT_FONT}")
    return ImageFont.truetype(str(DEFAULT_FONT), size)


def fit_font(draw: ImageDraw.ImageDraw, text: str, max_size: int, max_width: int) -> ImageFont.FreeTypeFont:
    size = max_size
    while size > 20:
        candidate = font(size)
        if draw.textbbox((0, 0), text, font=candidate)[2] <= max_width:
            return candidate
        size -= 1
    return font(size)


def shadow_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    *,
    face: ImageFont.FreeTypeFont,
    fill: str,
    shadow: int = 4,
) -> None:
    x, y = xy
    draw.text((x + shadow, y + shadow), text, font=face, fill=(0, 0, 0, 180))
    draw.text((x, y), text, font=face, fill=fill)


def darken_header(image: Image.Image) -> None:
    overlay = Image.new("RGBA", image.size)
    pixels = overlay.load()
    for x in range(image.width):
        # Strong copy-safe region on the left; let the party art breathe on the right.
        alpha = round(205 - 115 * (x / max(1, image.width - 1)))
        for y in range(image.height):
            pixels[x, y] = (0, 9, 13, alpha)
    image.alpha_composite(overlay)


def build_header(source: Image.Image, output: Path) -> None:
    image = cover(source, (1300, 372), x_anchor=0.5).convert("RGBA")
    darken_header(image)
    draw = ImageDraw.Draw(image)
    shadow_text(draw, (70, 105), "AI VOICE PACK", face=font(88), fill=ORANGE)
    subtitle = "SHADOWRUN: DRAGONFALL  |  DIRECTOR'S CUT"
    shadow_text(
        draw,
        (74, 232),
        subtitle,
        face=fit_font(draw, subtitle, 31, 790),
        fill=WHITE,
        shadow=2,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, optimize=True)


def build_gallery(source: Image.Image, output: Path) -> None:
    image = cover(source, (1920, 1080), x_anchor=0.35).convert("RGBA")
    image.alpha_composite(Image.new("RGBA", image.size, (0, 7, 10, 118)))

    # A left-to-right veil keeps every line readable without obscuring the Dragonfall crew.
    veil = Image.new("RGBA", image.size)
    pixels = veil.load()
    for x in range(image.width):
        alpha = max(0, round(155 * (1 - x / 1560)))
        for y in range(image.height):
            pixels[x, y] = (0, 0, 0, alpha)
    image.alpha_composite(veil)

    draw = ImageDraw.Draw(image)
    shadow_text(draw, (132, 105), "AI VOICE PACK", face=font(126), fill=ORANGE, shadow=5)

    subtitle = "Full voice acting for Shadowrun: Dragonfall  |  Director's Cut"
    shadow_text(
        draw,
        (138, 280),
        subtitle,
        face=fit_font(draw, subtitle, 49, 1645),
        fill=WHITE,
        shadow=3,
    )

    bullets = [
        "241 characters, individually cast",
        "13,900+ voiced dialogue nodes across every route",
        "Narration, examine one-liners, and combat barks",
        "Variant-aware delivery for race, gender, and story choices",
        "Optional AI portraits for 117 previously unseen speakers",
    ]
    bullet_face = font(42)
    y = 438
    for line in bullets:
        shadow_text(draw, (138, y), line, face=bullet_face, fill=ORANGE, shadow=3)
        y += 70

    footer = "Drop-in ZIP. BepInEx bundled. No separate dependencies."
    shadow_text(
        draw,
        (138, 918),
        footer,
        face=fit_font(draw, footer, 34, 1645),
        fill=MUTED,
        shadow=2,
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "media" / "dragonfall")
    args = parser.parse_args()
    if not args.source.exists():
        raise SystemExit(f"Dragonfall Steam artwork not found: {args.source}")

    source = Image.open(args.source).convert("RGB")
    build_header(source, args.output_dir / "header_1300x372.png")
    build_gallery(source, args.output_dir / "gallery_stats_1920x1080.png")
    print(f"wrote {args.output_dir / 'header_1300x372.png'}")
    print(f"wrote {args.output_dir / 'gallery_stats_1920x1080.png'}")


if __name__ == "__main__":
    main()
