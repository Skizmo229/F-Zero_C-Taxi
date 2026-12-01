"""The C-TAXI logo (c-taxi.png) under F-ZERO on the title screen, in yellow.

    python tools/ctaxi_logo.py       # -> out/ctaxi_logo.png (the sprite, and on the title)

The PNG is white lettering on transparency (214 x 56, anti-aliased). It's scaled to fit the
24 lines between the F-ZERO logo (y 32-79) and GRAND PRIX (y 104), filled with a yellow to
orange gradient from top to bottom (the F-ZERO logo has a pink to purple one), and given a
dark outline like F-ZERO's so it reads over the track. The result is 16x16 sprites in
sprite palette 3 (empty on the title), using the player car's sprite tiles from 160 on, which
the title doesn't use (each race start uploads the car again; the sound test's small scopes
share them, so sound_viz.py uploads the logo again whenever they go away). The runtime side
(palette, OAM entries 110-123, the upload) is in sound_viz.py.
"""
import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "c-taxi.png")

TEXT_H = 22                 # the lettering's height; plus the outline: 24 lines
STRETCH = 1.3               # wider than the PNG's proportions: at 22 lines the letters run
THRESHOLD = 150             # together otherwise (coverage, of 255, that counts as filled)
DASH_CUT = (57, 79)         # PNG columns left out: the dash (46-89, longer than the C) halved
                            # (2026-12-01, the user's request); only the dash is in 46-89
TOP = 80                    # first line (the F-ZERO logo's last is 79)
CENTRE_X = 124              # under F-ZERO's lettering (x 62-186)
TILE0 = 160                 # first sprite tile (a 16-tile-wide grid, like VRAM's)
PALETTE = 3
OAM_FIRST = 110             # OAM entries 110-123 (7 x 2 sprites)

# Palette 3 (BGR555). 1: outline; 2-7: top to bottom, pale yellow to orange.
def _c(r, g, b):
    return r | g << 5 | b << 10


COLOURS = [0, _c(6, 3, 0),
           _c(31, 31, 18), _c(31, 31, 6), _c(31, 29, 0), _c(31, 25, 0), _c(31, 21, 0), _c(30, 16, 0)]
COLOURS += [0] * (16 - len(COLOURS))


def pixels():
    """-> (width, height, rows of palette indices)"""
    im = Image.open(SRC).convert("RGBA")
    alpha = im.getchannel("A")
    # the dash, half as long: its middle columns cut out (nothing else is in them)
    a, b = DASH_CUT
    left, right = alpha.crop((0, 0, a, alpha.height)), alpha.crop((b, 0, alpha.width, alpha.height))
    alpha = Image.new("L", (left.width + right.width, alpha.height))
    alpha.paste(left, (0, 0))
    alpha.paste(right, (left.width, 0))
    bbox = alpha.point(lambda a: 255 if a > 64 else 0).getbbox()
    alpha = alpha.crop(bbox)
    w0, h0 = alpha.size
    tw = round(w0 * TEXT_H / h0 * STRETCH)
    small = alpha.resize((tw, TEXT_H), Image.LANCZOS)
    w, h = tw + 2, TEXT_H + 2
    fill = [[False] * w for _ in range(h)]
    for y in range(TEXT_H):
        for x in range(tw):
            fill[y + 1][x + 1] = small.getpixel((x, y)) >= THRESHOLD
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            if fill[y][x]:
                row.append(2 + min(5, (y - 1) * 6 // TEXT_H))
            elif any(0 <= y + dy < h and 0 <= x + dx < w and fill[y + dy][x + dx]
                     for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                row.append(1)
            else:
                row.append(0)
        rows.append(row)
    return w, h, rows


def layout():
    """-> (tile data for the 16-wide tile rows from TILE0, OAM entries (4 bytes each), size)"""
    w, h, rows = pixels()
    sw, sh = -(-w // 16), -(-h // 16)            # 16x16 sprites across / down
    assert sw <= 8 and sh <= 3, (sw, sh)
    x0 = CENTRE_X - w // 2
    grid = [[0] * (sw * 16) for _ in range(sh * 16)]
    for y in range(h):
        for x in range(w):
            grid[y][x] = rows[y][x]
    tiles = bytearray(sh * 2 * 16 * 32)          # tile rows of 16 tiles
    for ty in range(sh * 2):
        for tx in range(sw * 2):
            t = bytearray(32)
            for r in range(8):
                for c in range(8):
                    v = grid[ty * 8 + r][tx * 8 + c]
                    bit = 0x80 >> c
                    for p in range(4):
                        if v >> p & 1:
                            t[(p >> 1) * 16 + r * 2 + (p & 1)] |= bit
            off = (ty * 16 + tx) * 32
            tiles[off:off + 32] = t
    oam = bytearray()
    for j in range(sh):
        for i in range(sw):
            tile = TILE0 + j * 32 + i * 2
            oam += bytes([x0 + 16 * i, TOP + 16 * j, tile & 0xFF, 0x30 | PALETTE << 1 | tile >> 8])
    return bytes(tiles), bytes(oam), (w, h, x0)


def palette():
    return b"".join(c.to_bytes(2, "little") for c in COLOURS)


def preview(title_png=None):
    w, h, rows = pixels()
    rgb = [(0, 0, 0, 0)] + [((c & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31, (c >> 10) * 255 // 31, 255)
                            for c in COLOURS[1:]]
    im = Image.new("RGBA", (w, h))
    for y in range(h):
        for x in range(w):
            im.putpixel((x, y), rgb[rows[y][x]])
    if title_png:
        bg = Image.open(title_png).convert("RGBA")
        bg.alpha_composite(im, (CENTRE_X - w // 2, TOP))
        im = bg
    return im


if __name__ == "__main__":
    import sys
    out = os.path.join(ROOT, "out", "ctaxi_logo.png")
    im = preview(sys.argv[1] if len(sys.argv) > 1 else None)
    im.resize((im.width * 3, im.height * 3), Image.NEAREST).save(out)
    tiles, oam, (w, h, x0) = layout()
    print(f"{w} x {h} at x {x0}, y {TOP}; {len(oam) // 4} sprites; wrote {out}")
