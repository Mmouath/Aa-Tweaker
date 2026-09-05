"""Regenerates the Inno Setup wizard images from the high-res logo.

Run from the installer/ directory:
    python make_images.py

Outputs wizard.bmp (164x314) and wizard_small.bmp (55x55).
"""
import os

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.normpath(os.path.join(HERE, "..", "assets", "Aa-Tweaker.png"))


def main():
    logo = Image.open(LOGO).convert("RGBA")

    bg = Image.new("RGBA", (164, 314), "#000802")
    top = 26
    l = logo.resize((150, 150), Image.LANCZOS)

    glow = Image.new("RGBA", (164, 314), (0, 0, 0, 0))
    band = Image.new("RGBA", (150, 150), (0, 255, 65, 22))
    glow.paste(band, (7, top))
    glow = glow.filter(ImageFilter.GaussianBlur(26))

    final = Image.alpha_composite(bg, glow)
    holder = Image.new("RGBA", (164, 314), (0, 0, 0, 0))
    holder.alpha_composite(l, (7, top))
    final = Image.alpha_composite(final, holder)
    final.convert("RGB").save(os.path.join(HERE, "wizard.bmp"))

    small = Image.new("RGB", (55, 55), "#000802")
    ls = logo.resize((44, 44), Image.LANCZOS)
    small.paste(ls, ((55 - 44) // 2, (55 - 44) // 2), ls.split()[3])
    small.save(os.path.join(HERE, "wizard_small.bmp"))


if __name__ == "__main__":
    main()