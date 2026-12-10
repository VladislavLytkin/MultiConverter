"""Generate installer artwork from assets/icon-mac.png.

    python installer/make_artwork.py

Writes to installer/artwork/:
  wizard-*.bmp        Inno Setup side panel (100 %, 150 %, 200 % DPI)
  wizard-small-*.bmp  Inno Setup header icon
  dmg-background.png  macOS disk image window (+ @2x for Retina)

The generated files are committed, so this only needs to run when the icon or text changes.
Requires Pillow and a sans-serif font (Inter, Helvetica, Segoe UI or DejaVu Sans).
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "artwork"
ICON = Image.open(ROOT / "assets" / "icon-mac.png").convert("RGBA")

TOP = (64, 128, 245)      # colours sampled from the icon gradient
BOTTOM = (110, 64, 238)

FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/segoeuib.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
FONT_REGULAR = [
    "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES if bold else FONT_REGULAR:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


def gradient(w: int, h: int, top, bottom) -> Image.Image:
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(round(a + (b - a) * t) for a, b in zip(top, bottom))
        for x in range(w):
            px[x, y] = c
    return img


def icon(size: int, shadow: bool = False) -> Image.Image:
    ic = ICON.resize((size, size), Image.LANCZOS)
    if not shadow:
        return ic
    pad = size // 6
    canvas = Image.new("RGBA", (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sh.paste((20, 10, 60, 90), (pad, pad + size // 20), ic.split()[3])
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(size / 18)))
    canvas.alpha_composite(ic, (pad, pad))
    return canvas


def centered_text(draw: ImageDraw.ImageDraw, cx: int, y: int, text: str, fnt, fill) -> None:
    w = draw.textlength(text, font=fnt)
    draw.text((cx - w / 2, y), text, font=fnt, fill=fill)


# ------------------------------------------------------------------ Inno Setup side panel
def wizard(scale: float) -> Image.Image:
    w, h = round(164 * scale), round(314 * scale)
    img = gradient(w, h, TOP, BOTTOM).convert("RGBA")
    # soft light circle behind the icon
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((w * 0.05, h * 0.16, w * 0.95, h * 0.16 + w * 0.9),
                                 fill=(255, 255, 255, 40))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(14 * scale)))
    ic = icon(round(96 * scale), shadow=True)
    img.alpha_composite(ic, ((w - ic.width) // 2, round(h * 0.2)))
    d = ImageDraw.Draw(img)
    centered_text(d, w // 2, round(h * 0.62), "MultiConverter", font(round(17 * scale)), "white")
    centered_text(d, w // 2, round(h * 0.62 + 26 * scale), "Any file, any format",
                  font(round(10.5 * scale), bold=False), (230, 232, 255))
    centered_text(d, w // 2, h - round(26 * scale), "Made by Vladislav",
                  font(round(9.5 * scale), bold=False), (215, 218, 255))
    return img.convert("RGB")


def wizard_small(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (255, 255, 255, 255))
    ic = icon(round(size * 0.9))
    img.alpha_composite(ic, ((size - ic.width) // 2, (size - ic.height) // 2))
    return img.convert("RGB")


# ------------------------------------------------------------------ macOS DMG window
DMG_W, DMG_H = 640, 400
APP_POS, LINK_POS = (170, 205), (470, 205)   # also used in dmg_settings.py


def dmg_background(scale: int) -> Image.Image:
    w, h = DMG_W * scale, DMG_H * scale
    img = gradient(w, h, (250, 250, 255), (236, 236, 252)).convert("RGBA")
    d = ImageDraw.Draw(img)
    # top band in the icon colours
    band = gradient(w, 70 * scale, TOP, BOTTOM).convert("RGBA")
    img.alpha_composite(band)
    ic = icon(40 * scale)
    img.alpha_composite(ic, (24 * scale, 15 * scale))
    d.text((76 * scale, 17 * scale), "MultiConverter", font=font(22 * scale), fill="white")
    d.text((78 * scale, 45 * scale), "Local file converter for macOS, Windows and Linux",
           font=font(11 * scale, bold=False), fill=(230, 232, 255))
    # arrow between the app and the Applications link
    y = APP_POS[1] * scale
    x0, x1 = (APP_POS[0] + 78) * scale, (LINK_POS[0] - 78) * scale
    col = (120, 110, 235, 255)
    d.line((x0, y, x1 - 14 * scale, y), fill=col, width=5 * scale)
    d.polygon([(x1, y), (x1 - 20 * scale, y - 13 * scale), (x1 - 20 * scale, y + 13 * scale)], fill=col)
    centered_text(d, w // 2, 300 * scale, "Drag MultiConverter to Applications to install",
                  font(13 * scale, bold=False), (70, 70, 95))
    centered_text(d, w // 2, 362 * scale, "Made by Vladislav", font(10 * scale, bold=False),
                  (140, 140, 165))
    return img.convert("RGB")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for pct, scale in ((100, 1), (150, 1.5), (200, 2)):
        wizard(scale).save(OUT / f"wizard-{pct}.bmp")
        wizard_small(round(55 * scale)).save(OUT / f"wizard-small-{pct}.bmp")
    dmg_background(1).save(OUT / "dmg-background.png", optimize=True)
    dmg_background(2).save(OUT / "dmg-background@2x.png", optimize=True)
    print("artwork written to", OUT)


if __name__ == "__main__":
    main()
