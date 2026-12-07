"""Draw the Calx Renders header/footer logo: the new fanlight mark plus live-type text.

  python3 tools/make_logo.py        (needs Pillow)

Writes tools/static/calx-renders-logo.png, which build.py copies to docs/assets/.
The layout copies the old logo (wp-content/uploads/2022/03/3-1.jpg, 1426x400): same canvas
shape and padding, so the header and footer keep their size; mark on the left, then
  TRADITIONAL CRAFTSMANSHIP                 small italic caps, near-black
  CALX RENDERS                              large serif caps, the old logo's red
  Historic Building Conservation & Repair   italic, near-black
Font: Cormorant Garamond (SIL OFL, tools/fonts/), the closest free match to the old lettering
and the serif used across the Vitruvian Lime family.
"""
import os
from PIL import Image, ImageDraw, ImageFont

TOOLS = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(TOOLS, 'fonts')
MARK = os.path.join(TOOLS, 'brand', 'calx-mark.png')
OUT = os.path.join(TOOLS, 'static', 'calx-renders-logo.png')

S = 2                      # drawn at 2x the old logo's pixel size, for sharp high-DPI screens
W, H = 1426 * S, 400 * S
RED = (153, 52, 54)        # sampled from the old wordmark
INK = (35, 31, 32)         # the old logo's black lines

TEXT_X = 415 * S           # where the old text column starts
MARK_RIGHT = 383 * S       # where the old mark ended


def font(name, weight, size):
    f = ImageFont.truetype(os.path.join(FONTS, name), size)
    f.set_variation_by_axes([weight])
    return f


def fit(name, weight, text, width):
    """Largest font size at which text is no wider than width."""
    size = 10
    while font(name, weight, size + 1).getlength(text) <= width:
        size += 1
    return font(name, weight, size)


def cap_top(f, text):
    return f.getbbox(text)[1]   # offset from the draw origin to the top of the capitals


def main():
    img = Image.new('RGBA', (W, H), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)

    lines = [  # text, font file, weight, target width, top of capitals (old logo, 1x px)
        ('TRADITIONAL CRAFTSMANSHIP', 'CormorantGaramond-Italic.ttf', 600, 435, 113, INK),
        ('CALX RENDERS', 'CormorantGaramond.ttf', 500, 830, 177, RED),
        ('Historic Building Conservation & Repair', 'CormorantGaramond-Italic.ttf', 600, 612, 300, INK),
    ]
    bottom = 0
    for text, fname, weight, width, top, colour in lines:
        f = fit(fname, weight, text, width * S)
        y = top * S - cap_top(f, text)
        d.text((TEXT_X, y), text, font=f, fill=colour)
        bottom = max(bottom, d.textbbox((TEXT_X, y), text, font=f)[3])

    # mark: square, bottom-aligned with the last line, top level with the first line
    first_top = lines[0][4] * S
    side = bottom - first_top
    mark = Image.open(MARK).convert('RGBA')
    mark = mark.crop(mark.getchannel('A').getbbox()).resize((side, side), Image.LANCZOS)
    img.alpha_composite(mark, (MARK_RIGHT - side, first_top))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT, optimize=True)
    print('wrote', OUT, img.size)


if __name__ == '__main__':
    main()
