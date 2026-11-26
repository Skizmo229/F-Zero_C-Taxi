"""The unlockable fifth car: Crazy Taxi's traffic sedan (ct_models.TRAFFIC, the generic cars'
model), its paint cycling through every hue. It drives as Axel's car does.

Unlocking it: the Master ending in all three leagues (each sets its bit in save RAM $70:0200,
with the complement at $0201: the game never uses $200 on, so a new save has garbage there),
or, until power-off, L R L R L R on the title menu (the menu's confirm sound answers).

Graphics: the sedan goes through taxi_gfx's pipeline as an extra car (taxi_gfx.EXTRA_CARS),
into a bank of its own laid out like the Blue Falcon's ($08 -> $1C), car-select views in $1D
(and pre-mirrored in $1E), with its own palette: the turntable's paint is rendered in a
marker colour (ct_models.PAINT), so the body's pixels are known exactly and take five paint
shades (entries 3-6 and 8), which the NMI rewrites every HUE_FRAMES frames from HUE_TABLE;
the rest (tyres, glass, chrome, lights, the plate) keep fixed colours. It has no driver.

The car index $52 stays Axel's (0) for the sedan, so the handling, the engine note and every
other per-car table are his; a flag (SEDAN) says it's the sedan, and the places that pick the
player's pictures read it:
* race start: the race tiles' and lives icon's bank ($00:D22A, $00:B12D -> $1C), the jump
  view's source ($00:F15B: the NMI copies it at a jump), the drift tiles (taxi_gfx's loader:
  index DRIFT_INDEX); palette 4 cycles (the race sends the whole palette buffer, $0500, to
  CGRAM every frame);
* car select (bank $03, traced in Mesen): the screen is four ready-made BG2 panels, one per
  list row (the arrow, the other cars' dim icons, the stats box); the row only moves BG2's
  scroll. Unlocked, the setup ($03:85DC, after the game decodes its maps) uploads five-row
  versions (a 32-pixel pitch instead of 40, from the game's own maps; PANELS) and the
  sedan's dim icon (BG tiles $1A0-$1AE, in BG palette 1's spare entries 9-15: the font only
  uses 0-7), and the sedan's panel (Axel's stats under a SEDAN header) takes the fourth
  row's screen while its row is chosen (the NMI swaps 2 KB). The cursor ($03:8641) allows
  row 4 and sets $52 and the flag; the scroll ($03:8AB9), the car's y ($03:8AF6) and the
  YES/NO position ($03:887B) know the fifth row; the car-select views come from $1D/$1E
  (taxi_gfx's view-bank hook); the highlighted car's palette (OBJ 4) and the header box's
  colours cycle too.
* the title's init (sound_test.py) clears the flag and the five-row state.
"""
import colorsys
import os

import numpy as np
from PIL import Image

import taxi_gfx as g

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

NAME = "sedan"
BANK = 0x1C                     # its race tiles, views, icons (a copy of bank $08, redrawn)
VIEW_BANKS = (0x1D, 0x1E)       # its car-select views, normal and pre-mirrored (taxi_gfx.write_view_banks)
DATA = 0x1F8000                 # bank $1F: the rest (below)
# its drift tiles (0x200): where the drift loader (taxi_gfx) finds car "0x20" (DRIFT_TILES +
# 0x200 * index, bank $13)
DRIFT_INDEX = 0x20
DRIFT = g.DRIFT_TILES + 0x200 * DRIFT_INDEX
JUMP = DATA + 0x200             # its jump view (0x180)
RACE_PAL = DATA + 0x380         # its race palette (0x20; the hue table's first step)
MENU_PAL = DATA + 0x3A0         # its menu palette (0x20)
HUE_TABLE = DATA + 0x400        # HUES steps x 0x20: palette 4 for each hue
HUES = 48

PAINT = [3, 4, 5, 6, 8]         # the paint shades' entries, light to dark
TAIL = g.TAIL                   # 7, cycled by the game
# The fixed entries: name -> (entry, colour)
FIXED = {
    "black": (1, (36, 32, 36)),
    "white": (2, (236, 236, 236)),
    "glass": (9, (62, 70, 88)),
    "grey": (10, (112, 118, 132)),
    "chrome": (11, (184, 192, 204)),
    "amber": (12, (236, 150, 40)),
    "plate": (13, (48, 64, 150)),
    "dark": (14, (78, 80, 90)),
    "lens": (15, (150, 24, 28)),
}
SAT = 0.80                      # the paint's saturation
# the paint shades' brightness (HSV value), light to dark: fitted to the render's paint below
_values = None


def paint_values():
    """Five brightness levels for the paint, from the render's paint pixels (quantiles)."""
    global _values
    if _values is None:
        old = g.CAR
        g.use_car(NAME)
        vals = []
        for f in (37, 40, 45, 62):
            a = g.frames()[f].reshape(-1, 4).astype(float)
            a = a[a[:, 3] > 128]
            m = _paint_mask(a[:, 0], a[:, 1], a[:, 2])
            vals.append((a[m, 0] + a[m, 2]) / 2 / 255)
        v = np.concatenate(vals)
        _values = [float(np.quantile(v, q)) for q in (0.93, 0.72, 0.5, 0.28, 0.08)]
        g.use_car(old)
    return _values


def _paint_mask(r, gg, b):
    return (np.minimum(r, b) - gg) > 0.35 * np.maximum(np.maximum(r, b), 1)


def hue_palette(h):
    """The 16 entries for hue h (0..1)."""
    out = [None] * 16
    out[TAIL] = (200, 0, 0)
    for name, (i, c) in FIXED.items():
        out[i] = c
    for i, v in zip(PAINT, paint_values()):
        out[i] = tuple(int(round(x * 255)) for x in colorsys.hsv_to_rgb(h, SAT, min(1.0, v * 1.08)))
    return out


BASE_HUE = 0.0                  # red: the palette the sprites are drawn against


def quantize(img):
    """RGBA (alpha 0..1, colours 0..255) -> indices: paint by brightness to the five shades,
    the tail lights' reds to 7, the rest to the nearest fixed colour."""
    r, gg, b = (img[..., k] for k in range(3))
    paint = _paint_mask(r, gg, b)
    v = (r + b) / 2 / 255
    vals = np.array(paint_values())
    shade = np.abs(v[..., None] - vals[None, None]).argmin(-1)
    pidx = np.array(PAINT)[shade]
    red = (r > 120) & (r > gg * 1.8) & (r > b * 1.5) & ~paint
    amber = (r > 170) & (gg > 90) & (b < 90) & ~paint & ~red
    names = [n for n in FIXED if n not in ("amber", "lens")]
    cols = np.array([FIXED[n][1] for n in names], float)
    lab = g._lab(img[..., :3])
    d = ((lab[..., None, :] - g._lab(cols)[None, None]) ** 2).sum(-1)
    fidx = np.array([FIXED[n][0] for n in names])[d.argmin(-1)]
    idx = np.where(paint, pidx, np.where(red, TAIL, np.where(amber, FIXED["amber"][0], fidx)))
    return np.where(img[..., 3] >= 0.5, idx, 0).astype(np.uint8)


def register():
    g.EXTRA_CARS[NAME] = dict(
        bank=BANK, view_banks=VIEW_BANKS, palette=hue_palette(BASE_HUE), quantize=quantize,
        driver=False, drift=g._rom_addr(DRIFT), jump=g._rom_addr(JUMP),
        race_pal=g._rom_addr(RACE_PAL), menu_pal=g._rom_addr(MENU_PAL))


def hue_table():
    """HUES palettes of 0x20 bytes: the hue going round once."""
    out = bytearray()
    for k in range(HUES):
        pal = hue_palette((BASE_HUE + k / HUES) % 1.0)
        for c in pal:
            out += (g.rgb15(c) if c else 0).to_bytes(2, "little")
    return bytes(out)


def write_graphics(rom, log=print):
    """Bank $1C (from a copy of $08), its view banks, drift tiles, jump view, palettes."""
    register()
    src, dst = g.lorom(0x08, 0x8000), g.lorom(BANK, 0x8000)
    assert set(rom[dst:dst + 0x8000]) == {0xFF}, f"bank ${BANK:02X} isn't free"
    rom[dst:dst + 0x8000] = rom[src:src + 0x8000]
    d = g._rom_addr(DATA)
    assert set(rom[d:d + 0x400 + 0x20 * HUES]) == {0xFF}, "bank $1F isn't free"
    dr = g._rom_addr(DRIFT)
    assert set(rom[dr:dr + 0x200]) == {0xFF}, "the sedan's drift tiles' space isn't free"
    old = g.CAR
    g.use_car(NAME)
    g.write_palette(rom)
    g.write_player(rom)
    rv = g.write_rivals(rom, table=g.ORIG_VIEWS)
    sv = g.write_small_views(rom, table=g.ORIG_VIEWS)
    g.write_lives(rom)
    g.write_view_banks(rom, g.VIEWS)
    g.write_icons(rom)
    g.write_jump(rom)
    g.use_car(old)
    t = g._rom_addr(HUE_TABLE)
    rom[t:t + 0x20 * HUES] = hue_table()
    log(f"sedan: bank ${BANK:02X} ({len(g.POSES)} race poses, {len(rv)} views, {len(sv)} far views, "
        f"icons, lives), views in ${VIEW_BANKS[0]:02X}/${VIEW_BANKS[1]:02X}, {HUES} hues")


# ------------------------------------------------------------------ the game side (65816)

import sound_test as st
from sound_test import assemble, lorom, _hook
import sound_viz as sv

CODE_BANK, CODE_ADDR = 0x13, 0xC200
SEDAN, SEDAN_VALUE = st.SEDAN_FLAG, 0xA7     # the sedan is the chosen car ($52 says Axel's)
HUE_ON, HUE_ON_VALUE = st.SEDAN_HUE_ON, 0x6B  # a race with it has started (cleared on the title)
HUE_PHASE = 0x7EFFE6            # the hue's clock (a word): the step (0..HUES-1) in its high byte
HUE_STEP = HUE_PHASE + 1
TRAFFIC_STEP = 0x7EFFD1         # the traffic's hue for this race (picked at its start)
CHEAT_POS, CHEAT = 0x7EFFE8, 0x7EFFE9        # the title code's progress; "SD" once entered
CHEAT_VALUE = b"SD"
MENU5, MENU5_VALUE = st.SEDAN_MENU5, 0x35    # the car select has the fifth row (cleared on the title)
PANEL_WANT, PANEL_HAVE, HUE_DIRTY, TEMP = 0x7EFFEC, 0x7EFFED, 0x7EFFEE, 0x7EFFEF
FLY, FLY_VALUE = st.MASTER_FLY, st.MASTER_FLY_VALUE   # the Master ending's flyover (flyover.py)
MASTER = 0x700200               # save RAM: bit per league whose Master ending was reached, and
MASTER_CHECK = 0x700201         # its complement (unused by the game; garbage on a new save)
HUE_FRAMES = 3                  # frames per hue step on the menus
# In a race the clock runs with the player's speed ($0B20: about 4.5 per km/h; Axel's top
# speed, 457 km/h, is about 2040): speed >> SPEED_SHIFT per frame, in 1/256ths of a step, so
# a turn of the hue takes about a second at top speed and stops when the car does.
SPEED = 0x0B20
SPEED_SHIFT = 3
# The traffic (the generic cars, which take one of sprite palettes 0-2 each) get the sedan's
# colours too, without cycling: each race start picks a hue from the frame counter, and the
# three palettes take it and the hues a third and two thirds of the way round from it. Their
# paint, entries 4 (light) and 5 (shaded), comes from HUE_TABLE's entries 3 and 5.
TRAFFIC_ENTRIES = ((4, 3), (5, 5))
CHEAT_CODE = [0x20, 0x10] * 3   # L, R, L, R, L, R ($67: L $20, R $10)

# Where the race start reads the car for the player's graphics ($52 stays Axel's: handling):
HOOK_TILES = (0x00, 0xD22A, bytes.fromhex("a5521869088d0443"))   # LDA $52; CLC; ADC #8; STA $4304
HOOK_LIVES = (0x00, 0xB12D, bytes.fromhex("a55209088d0443"))     # LDA $52; ORA #8; STA $4304
HOOK_JUMP = (0x00, 0xF15B, bytes.fromhex("ad52000aa8b96af18df80a"))  # LDA $0052; ASL; TAY; LDA $F16A,y; STA $0AF8
DRIFT_READ = (0x13, 0x8B05, bytes.fromhex("af520000290300"))      # LDA $000052; AND #$0003 (the drift loader)
PAINT_WORDS = [i for i in range(2, 16) if i != TAIL]               # palette 4 entries the hue rewrites

# The car select (bank $03; see the module docstring)
HOOK_SETUP = (0x03, 0x85DC, bytes.fromhex("a652bf7b860385 5a".replace(" ", "")))   # LDX $52; LDA table,x; STA $5A
HOOK_CURSOR = (0x03, 0x8641, bytes.fromhex("a5688920d00989 08d00f8904d0126ba65ae003d011a200800ea65af01cca8007a65ae003f013e8865abf7b86038552"
                                           .replace(" ", "")))
HOOK_SCROLL = (0x03, 0x8AB9, bytes.fromhex("a65abfd18a03857a6479bfd58a03857c647b"))
HOOK_SPRITE_Y = (0x03, 0x8AF6, bytes.fromhex("a65abf0a8b03"))     # LDX $5A; LDA $03:8B0A,x
HOOK_YESNO = (0x03, 0x887B, bytes.fromhex("a55a0aaa"))             # LDA $5A; ASL; TAX
HOOK_MASTER = (0x03, 0x9BA8, bytes.fromhex("ad3d0ff0034cb29c"))   # LDA $0F3D; BEQ $9BB0; JMP $9CB2
VIEW_BANK_HOOK = 0xF2EE          # bank $00: taxi_gfx's JSL to the view-bank routine
ROWS = [0, 2, 1, 3, 0]           # list row -> $52 (the fifth: Axel's car underneath)
ROW_Y5 = [68, 100, 132, 164, 196]  # the highlighted car's bottom y per row, five rows
PANELS = 0x1F9000               # five BG2 screens of 0x800 bytes: rows 0-3 (five-row lists), sedan
DIM_TILES = 0x1FB800            # the sedan's dim list icon: 15 BG tiles (BG $1A0-$1AE, VRAM $4A00)
PURPLE = 0x1FBA00               # BG1 row 5, columns 2-8, for each of its four screens (7 words)
DIM_HUE = 0x1FBB00              # HUES x 3 words: BG palette 1 entries 13-15, the dim icon's paint
DIM_TILE0, DIM_VRAM = 0x1A0, 0x4A00
DIM_FIXED = {9: (36, 32, 36), 10: (62, 70, 88), 11: (112, 118, 132), 12: (190, 196, 206)}
DIM_MAP = {1: 9, 2: 12, 3: 13, 4: 13, 5: 14, 6: 14, 8: 15, 7: 15, 9: 10, 10: 11, 11: 12, 12: 12,
           13: 10, 14: 10, 15: 15}
HEADER = [0x22, 0x04, 0x03, 0x00, 0x0D]   # S E D A N in the header font (bottoms + $10)
# The sedan's panel's own tiles (its averaged stats and curve, sedan_stats.py) go in these BG
# tile numbers, which only Gus's panel uses; the panel swap uploads the sedan's (STAT_TILES)
# or Gus's own (STAT_GUS), each laid out run after run.
STAT_RUNS = [(0xA0, 14), (0xB7, 4), (0x6F, 3), (0x5F, 3)]   # (first tile, count)
STAT_TILES, STAT_GUS = 0x1FC000, 0x1FC400
BG_CHR = 0x3000                 # the car select's BG tile base (VRAM word address)


def decode_map(rom, off):
    """A car-select map stream ($03:9892's format) -> words."""
    out, x, last = [], off, 0
    while True:
        b = rom[x]
        if not b & 0x20:
            last = (b << 8) | rom[x + 1]
            out.append(last)
            x += 2
        elif b & 0x80:
            n = (b & 0x1F) + 1
            out += [((last >> 8) << 8) | rom[x + 1 + i] for i in range(n)]
            x += 1 + n
        elif not b & 0x40:
            out += [last] * ((b & 0x1F) + 1)
            x += 1
        else:
            return out


def panels(rom):
    """-> (five BG2 screens as word lists: rows 0-3 with five-row lists, then the sedan's;
    BG1's row-5 words per screen)."""
    bg2 = decode_map(rom, 0x7B8B0)
    bg1 = decode_map(rom, 0x7B2B0)
    assert len(bg2) == len(bg1) == 4096
    scr = [list(bg2[s * 1024:(s + 1) * 1024]) for s in range(4)]
    W = lambda m, r, c: m[r * 32 + c]
    # each car's dim icon (5x3 words) where it sits in another row's screen (old rows 6+5k)
    icons = []
    for k in range(4):
        m = scr[(k + 1) % 4]
        icons.append([[W(m, 6 + 5 * k + y, 4 + x) for x in range(5)] for y in range(3)])
        assert all(w != 0x00FF for row in icons[k] for w in row), k
    icons.append([[(1 << 10) | (DIM_TILE0 + 5 * y + x) for x in range(5)] for y in range(3)])
    blank = 0x00FF
    out = []
    for p in range(5):
        m = list(scr[min(p, 3)] if p < 4 else scr[0])
        for r in range(3, 26):
            for c in range(12):
                m[r * 32 + c] = blank
        m[(6 + 4 * p) * 32 + 2], m[(7 + 4 * p) * 32 + 2] = 0x003A, 0x003B
        for k in range(5):
            if k != p:
                for y in range(3):
                    for x in range(5):
                        m[(5 + 4 * k + y) * 32 + 4 + x] = icons[k][y][x]
        if p == 4:                      # the header: SEDAN in place of AXEL
            for c in range(15, 28):
                for r in (4, 5):
                    if m[r * 32 + c] not in (0x003D, 0x803E, 0xC03E):
                        m[r * 32 + c] = blank
            for i, t in enumerate(HEADER):
                m[4 * 32 + 19 + i] = t
                m[5 * 32 + 19 + i] = t + 0x10
        out.append(m)
    purple = []
    for s in range(4):
        row6 = bg1[s * 1024 + 6 * 32 + 2:s * 1024 + 6 * 32 + 9]
        purple.append(row6)
    return out, purple


def dim_icon_tiles():
    old = g.CAR
    g.use_car(NAME)
    big, _ = g.icon_images()
    g.use_car(old)
    q = np.vectorize(lambda v: DIM_MAP.get(int(v), 0))(big).astype(np.uint8)
    rows = g.tiles_of(q)                # 3 rows of 5
    return b"".join(g.enc4(t) for r in rows for t in r), q


def dim_hue_table():
    out = bytearray()
    for k in range(HUES):
        pal = hue_palette((BASE_HUE + k / HUES) % 1.0)
        for e in (3, 5, 8):
            c = tuple(v * g.MENU_DIM for v in pal[e])
            out += g.rgb15(c).to_bytes(2, "little")
    return bytes(out)


def dma(src, vram, size, ch=0):
    """8-bit code: a DMA from ROM to VRAM (word address) on channel ch."""
    b = 0x4300 + 0x10 * ch
    return [("LDA", "imm", 0x80), ("STA", "long", 0x002115),
            ("LDA", "imm", vram & 0xFF), ("STA", "long", 0x002116),
            ("LDA", "imm", vram >> 8), ("STA", "long", 0x002117),
            ("LDA", "imm", 0x01), ("STA", "long", b), ("LDA", "imm", 0x18), ("STA", "long", b + 1),
            ("LDA", "imm", src & 0xFF), ("STA", "long", b + 2),
            ("LDA", "imm", (src >> 8) & 0xFF), ("STA", "long", b + 3),
            ("LDA", "imm", src >> 16), ("STA", "long", b + 4),
            ("LDA", "imm", size & 0xFF), ("STA", "long", b + 5),
            ("LDA", "imm", size >> 8), ("STA", "long", b + 6),
            ("LDA", "imm", 1 << ch), ("STA", "long", 0x00420B)]


def program(next_nmi, view_bank_code, get_car):
    a = []
    # --- the title's frame (sound_test.py calls it; 8-bit): the cheat, L R L R L R
    a += ["title:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "long", CHEAT_POS), ("CMP", "imm", len(CHEAT_CODE)), ("BCC", "tpok"),
          ("LDA", "imm", 0x00), ("STA", "long", CHEAT_POS),
          "tpok:", ("LDA", "dp", 0x68), ("BNE", "treset"),
          ("LDA", "dp", 0x67), ("AND", "imm", 0xC0), ("BNE", "treset"),
          ("LDA", "dp", 0x67), ("AND", "imm", 0x30), ("BEQ", "tdone"),
          ("STA", "long", TEMP),
          ("LDA", "long", CHEAT_POS), ("TAX",), ("LDA", "longx", "code"),
          ("CMP", "long", TEMP), ("BNE", "tmiss"),
          ("INX",), ("TXA",), ("STA", "long", CHEAT_POS), ("CMP", "imm", len(CHEAT_CODE)), ("BNE", "tdone"),
          ("LDA", "imm", CHEAT_VALUE[0]), ("STA", "long", CHEAT),
          ("LDA", "imm", CHEAT_VALUE[1]), ("STA", "long", CHEAT + 1),
          ("LDA", "imm", 0x40), ("TSB", "dp", 0x47),           # the menu's confirm sound
          "treset:", ("LDA", "imm", 0x00), ("STA", "long", CHEAT_POS), ("BRA", "tdone"),
          "tmiss:", ("LDA", "long", TEMP), ("CMP", "imm", CHEAT_CODE[0]), ("BEQ", "tone"),
          ("LDA", "imm", 0x00), ("BRA", "tset"),
          "tone:", ("LDA", "imm", 0x01),
          "tset:", ("STA", "long", CHEAT_POS),
          "tdone:", ("PLP",), ("RTL",)]
    # unlocked (8-bit; carry = unlocked): the cheat, or Master cleared in all three leagues
    a += ["unlocked:", ("LDA", "long", CHEAT), ("CMP", "imm", CHEAT_VALUE[0]), ("BNE", "usave"),
          ("LDA", "long", CHEAT + 1), ("CMP", "imm", CHEAT_VALUE[1]), ("BEQ", "uyes"),
          "usave:", ("LDA", "long", MASTER), ("EOR", "long", MASTER_CHECK), ("CMP", "imm", 0xFF),
          ("BNE", "uno"), ("LDA", "long", MASTER), ("AND", "imm", 0x07), ("CMP", "imm", 0x07),
          ("BEQ", "uyes"),
          "uno:", ("CLC",), ("RTS",),
          "uyes:", ("SEC",), ("RTS",)]
    # --- the car select's setup (in place of $5A = table[$52]), after the maps are decoded
    a += ["setup:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "imm", 0x00), ("STA", "long", SEDAN), ("STA", "long", HUE_DIRTY),
          ("STA", "long", FLY),
          ("LDX", "dp", 0x52), ("LDA", "longx", 0x03867B), ("STA", "dp", 0x5A),
          ("JSR", "abs", "unlocked"), ("BCS", "sfive"),
          ("LDA", "imm", 0x00), ("STA", "long", MENU5), ("PLP",), ("RTL",),
          "sfive:", ("LDA", "imm", MENU5_VALUE), ("STA", "long", MENU5),
          ("LDA", "imm", 0x03), ("STA", "long", PANEL_WANT), ("STA", "long", PANEL_HAVE)]
    a += dma(PANELS, 0x1000, 0x2000) + dma(DIM_TILES, DIM_VRAM, 15 * 32)
    for s in range(4):
        a += dma(PURPLE + 14 * s, s * 0x400 + 5 * 32 + 2, 14)
    for e, c in DIM_FIXED.items():          # BG palette 1's spare entries: the dim icon's
        w = g.rgb15(tuple(v * g.MENU_DIM for v in c))
        a += [("LDA", "imm", w & 0xFF), ("STA", "long", 0x7E0500 + 2 * (16 + e)),
              ("LDA", "imm", w >> 8), ("STA", "long", 0x7E0500 + 2 * (16 + e) + 1)]
    a += [("PLP",), ("RTL",)]
    # --- the cursor (state 1, 8-bit): carry set and X = the new row if it moved
    a += ["cursor:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "imm", 0x03), ("STA", "long", TEMP),
          ("LDA", "long", MENU5), ("CMP", "imm", MENU5_VALUE), ("BNE", "cmax"),
          ("LDA", "imm", 0x04), ("STA", "long", TEMP),
          "cmax:", ("LDX", "dp", 0x5A),
          ("LDA", "dp", 0x68), ("AND", "imm", 0x20), ("BNE", "csel"),
          ("LDA", "dp", 0x68), ("AND", "imm", 0x08), ("BNE", "cup"),
          ("LDA", "dp", 0x68), ("AND", "imm", 0x04), ("BNE", "cdown"),
          "cno:", ("PLP",), ("CLC",), ("RTL",),
          "csel:", ("TXA",), ("CMP", "long", TEMP), ("BNE", "cinc"), ("LDX", "imm", 0x00), ("BRA", "cyes"),
          "cup:", ("TXA",), ("BEQ", "cno"), ("DEX",), ("BRA", "cyes"),
          "cdown:", ("TXA",), ("CMP", "long", TEMP), ("BEQ", "cno"),
          "cinc:", ("INX",),
          "cyes:", ("PLP",), ("SEC",), ("RTL",)]
    # setcar (X = the row): $52, the sedan flag, which panel screen 3 shows
    a += ["setcar:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "longx", "rows"), ("STA", "dp", 0x52),
          ("CPX", "imm", 0x04), ("BNE", "scnot"),
          ("LDA", "imm", SEDAN_VALUE), ("STA", "long", SEDAN),
          ("LDA", "imm", 0x04), ("STA", "long", PANEL_WANT), ("PLP",), ("RTL",),
          "scnot:", ("LDA", "imm", 0x00), ("STA", "long", SEDAN),
          ("LDA", "imm", 0x03), ("STA", "long", PANEL_WANT),
          ("LDA", "imm", 0x01), ("STA", "long", HUE_DIRTY), ("PLP",), ("RTL",)]
    # scroll (8-bit): BG2's screen for the row (the fifth shares the fourth's)
    a += ["scroll:", ("LDX", "dp", 0x5A), ("CPX", "imm", 0x04), ("BCC", "scok"), ("LDX", "imm", 0x03),
          "scok:", ("LDA", "longx", 0x038AD1), ("STA", "dp", 0x7A), ("STZ", "dp", 0x79),
          ("LDA", "longx", 0x038AD5), ("STA", "dp", 0x7C), ("STZ", "dp", 0x7B), ("RTL",)]
    # spritey (16-bit A on entry): the highlighted car's bottom y for the row
    a += ["spritey:", ("PHP",), ("SEP", "imm", 0x20), ("LDX", "dp", 0x5A),
          ("LDA", "long", MENU5), ("CMP", "imm", MENU5_VALUE), ("BEQ", "syfive"),
          ("LDA", "longx", 0x038B0A), ("PLP",), ("RTL",),
          "syfive:", ("LDA", "longx", "ytab"), ("PLP",), ("RTL",)]
    # yespos (8-bit): X = the row's YES/NO position index (the fifth: the fourth's screen)
    a += ["yespos:", ("LDA", "dp", 0x5A), ("CMP", "imm", 0x04), ("BCC", "ypok"), ("LDA", "imm", 0x03),
          "ypok:", ("ASL A",), ("TAX",), ("RTL",)]
    # viewbank (as taxi_gfx's, DB = $02): the sedan's car-select views on the menus
    a += ["viewbank:", ("LDA", "long", SEDAN), ("CMP", "imm", SEDAN_VALUE), ("BNE", "vborig"),
          ("LDA", "dp", 0x54), ("CMP", "imm", 0x01), ("BNE", "vborig"),
          ("LDA", "imm", VIEW_BANKS[1]), ("BIT", "dp", 0x24), ("BMI", "vbset"),
          ("LDA", "imm", VIEW_BANKS[0]),
          "vbset:", ("STA", "long", 0x7E0AF0), ("RTL",),
          "vborig:", ("JML", "long", view_bank_code)]
    # master: the Master ending's start (in place of LDA $0F3D; BEQ; JMP $9CB2)
    a += ["master:", ("db", bytes.fromhex("ad3d0f")), ("BNE", "mset"), ("JML", "long", 0x839BB0),
          "mset:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "long", MASTER), ("EOR", "long", MASTER_CHECK), ("CMP", "imm", 0xFF), ("BEQ", "mok"),
          ("LDA", "imm", 0x00), ("STA", "long", MASTER),
          "mok:", ("LDA", "dp", 0x90), ("AND", "imm", 0x03), ("TAX",),
          ("LDA", "long", MASTER), ("ORA", "longx", "bits"), ("STA", "long", MASTER),
          ("EOR", "imm", 0xFF), ("STA", "long", MASTER_CHECK),
          ("LDA", "imm", FLY_VALUE), ("STA", "long", FLY),           # the flyover (flyover.py)
          ("PLP",), ("JML", "long", 0x839CB2)]
    # race start: bank8 (8-bit A): the bank of the player's race tiles and lives icon
    a += ["bank8:", ("LDA", "dp", 0x51),
          "b8mod:", ("CMP", "imm", HUES), ("BCC", "b8m"), ("SBC", "imm", HUES), ("BRA", "b8mod"),
          "b8m:", ("STA", "long", TRAFFIC_STEP),
          ("LDA", "long", SEDAN), ("CMP", "imm", SEDAN_VALUE), ("BNE", "b8n"),
          ("LDA", "imm", HUE_ON_VALUE), ("STA", "long", HUE_ON),
          ("LDA", "imm", BANK), ("RTL",),
          "b8n:", ("LDA", "long", 0x000052), ("ORA", "imm", 0x08), ("RTL",)]
    # drift (16-bit A): the drift loader's car index
    a += ["drift:", ("LDA", "long", SEDAN), ("AND", "imm16", 0x00FF), ("CMP", "imm16", SEDAN_VALUE),
          ("BNE", "drn"), ("LDA", "imm16", DRIFT_INDEX), ("RTL",),
          "drn:", ("JSL", "long", get_car), ("AND", "imm16", 0x0003), ("RTL",)]   # (the demo's car in the demo)
    # jump (16-bit A, as at $F15B): the jump view's source
    a += ["jump:", ("LDA", "long", SEDAN), ("AND", "imm16", 0x00FF), ("CMP", "imm16", SEDAN_VALUE),
          ("BNE", "jn"),
          ("LDA", "imm16", JUMP >> 16), ("STA", "abs", 0x0AF0),
          ("LDA", "imm16", JUMP & 0xFFFF), ("STA", "abs", 0x0AF8), ("RTL",),
          "jn:", ("db", bytes.fromhex("ad52000aa8b96af18df80a")), ("RTL",)]
    # --- the NMI (8-bit, DB = 0)
    a += ["nmi:", ("PHP",), ("SEP", "imm", 0x30),
          # the hue's clock: the player's speed in a race ($54 = 2), steady elsewhere
          ("REP", "imm", 0x30), ("LDA", "dp", 0x54), ("AND", "imm16", 0x00FF), ("CMP", "imm16", 0x0002),
          ("BNE", "nsteady"),
          ("LDA", "abs", SPEED), ("BPL", "npos"), ("LDA", "imm16", 0x0000),
          "npos:"] + [("LSR A",)] * SPEED_SHIFT + [("BRA", "nadd"),
          "nsteady:", ("LDA", "imm16", 256 // HUE_FRAMES),
          "nadd:", ("CLC",), ("ADC", "long", HUE_PHASE),
          "nwrap:", ("CMP", "imm16", HUES * 256), ("BCC", "nwok"), ("SBC", "imm16", HUES * 256),
          ("BRA", "nwrap"),
          "nwok:", ("STA", "long", HUE_PHASE), ("SEP", "imm", 0x30),
          ("LDA", "dp", 0x54), ("CMP", "imm", 0x02), ("BNE", "nnotraf"), ("JSR", "abs", "traffic"),
          "nnotraf:",
          ("LDA", "dp", 0x54), ("CMP", "imm", 0x01), ("BNE", "nrace"),
          ("LDA", "long", MENU5), ("CMP", "imm", MENU5_VALUE), ("BNE", "nrace"),
          ("JMP", "abs", "nmenu"),
          # (not on the title and the records, $54 = 0: after the Master ending the game goes
          # to the records without the title's init, and palette 4 is Axel's icons there)
          "nrace:", ("LDA", "dp", 0x54), ("BEQ", "nskip"),
          ("LDA", "long", HUE_ON), ("CMP", "imm", HUE_ON_VALUE), ("BNE", "nskip"),
          ("LDA", "long", SEDAN), ("CMP", "imm", SEDAN_VALUE), ("BEQ", "non"),
          "nskip:", ("JMP", "abs", "nout"),
          "non:", ("JSR", "abs", "hue4"), ("JMP", "abs", "nout")]
    # the menus with the fifth row: the panel swap, the dim icon's paint, the sedan's hue
    a += ["nmenu:", ("LDA", "long", PANEL_WANT), ("CMP", "long", PANEL_HAVE), ("BNE", "nswap"),
          ("JMP", "abs", "npanel"),
          "nswap:", ("STA", "long", PANEL_HAVE), ("CMP", "imm", 0x04), ("BNE", "ngus"),
          ("JMP", "abs", "nsedanp"),
          "ngus:"]
    def stat_tiles(src):
        out, off = [], 0
        for first, n in STAT_RUNS:
            out += dma(src + off, BG_CHR + 16 * first, 32 * n, ch=2)
            off += 32 * n
        return out
    a += dma(PANELS + 3 * 0x800, 0x1C00, 0x800, ch=2) + stat_tiles(STAT_GUS)
    a += [("JMP", "abs", "npanel"), "nsedanp:"]
    a += dma(PANELS + 4 * 0x800, 0x1C00, 0x800, ch=2) + stat_tiles(STAT_TILES)
    a += ["npanel:", ("REP", "imm", 0x30), ("LDA", "long", HUE_STEP), ("AND", "imm16", 0x00FF),
          ("ASL A",), ("PHA",), ("ASL A",), ("CLC",),
          ("db", bytes([0x63, 0x01])),      # ADC 1,S: step * 6
          ("TAX",), ("PLA",)]
    for k, e in enumerate((13, 14, 15)):
        a += [("LDA", "longx", DIM_HUE + 2 * k), ("STA", "abs", 0x0500 + 2 * (16 + e))]
    a += [("SEP", "imm", 0x30),
          ("LDA", "long", SEDAN), ("CMP", "imm", SEDAN_VALUE), ("BNE", "nmrest"),
          ("JSR", "abs", "hue4"),
          ("REP", "imm", 0x30), ("LDA", "long", HUE_STEP), ("AND", "imm16", 0x00FF),
          ("ASL A",), ("ASL A",), ("ASL A",), ("ASL A",), ("ASL A",), ("TAX",)]
    for k, e in enumerate((3, 5, 8)):       # the header and box: BG palette 0 colours 3-5
        a += [("LDA", "longx", HUE_TABLE + 2 * e), ("STA", "abs", 0x0506 + 2 * k)]
    a += [("SEP", "imm", 0x30), ("LDA", "imm", 0x01), ("STA", "long", HUE_DIRTY), ("JMP", "abs", "nout"),
          "nmrest:", ("LDA", "long", HUE_DIRTY), ("BEQ", "nout"),
          ("LDA", "imm", 0x00), ("STA", "long", HUE_DIRTY),
          ("REP", "imm", 0x30)]
    for e in PAINT_WORDS:                   # Axel's own palette 4 back
        a += [("LDA", "long", PALETTE_ROM_LONG + 2 * e), ("STA", "abs", 0x0680 + 2 * e)]
    a += [("SEP", "imm", 0x30),
          "nout:", ("PLP",), ("JML", "long", next_nmi)]
    # traffic (8-bit in, out): sprite palettes 0-2's paint, a third of the hue apart
    a += ["traffic:", ("LDA", "long", TRAFFIC_STEP), ("CMP", "imm", HUES), ("BCC", "trok"),
          ("LDA", "imm", 0x00), ("STA", "long", TRAFFIC_STEP),
          "trok:"]
    for k in range(3):
        a += [("LDA", "long", TRAFFIC_STEP), ("CLC",), ("ADC", "imm", k * HUES // 3),
              ("CMP", "imm", HUES), ("BCC", f"tr{k}"), ("SBC", "imm", HUES),
              f"tr{k}:", ("REP", "imm", 0x30), ("AND", "imm16", 0x00FF)] + [("ASL A",)] * 5 + [("TAX",)]
        for e, src in TRAFFIC_ENTRIES:
            a += [("LDA", "longx", HUE_TABLE + 2 * src), ("STA", "abs", 0x0600 + 32 * k + 2 * e),
                  ("STA", "abs", 0x0700 + 32 * k + 2 * e)]
        a += [("SEP", "imm", 0x30)]
    a += [("RTS",)]
    # hue4 (8-bit in, out): palette 4's paint (and fixed colours) for the step, both copies
    a += ["hue4:", ("REP", "imm", 0x30), ("LDA", "long", HUE_STEP), ("AND", "imm16", 0x00FF),
          ("ASL A",), ("ASL A",), ("ASL A",), ("ASL A",), ("ASL A",), ("TAX",)]
    for e in PAINT_WORDS:
        a += [("LDA", "longx", HUE_TABLE + 2 * e), ("STA", "abs", 0x0680 + 2 * e),
              ("STA", "abs", 0x0780 + 2 * e)]
    a += [("SEP", "imm", 0x30), ("RTS",)]
    a += ["code:", ("db", bytes(CHEAT_CODE)), "rows:", ("db", bytes(ROWS)),
          "ytab:", ("db", bytes(ROW_Y5)), "bits:", ("db", bytes([1, 2, 4, 0]))]
    return assemble(a, CODE_ADDR, CODE_BANK)


PALETTE_ROM_LONG = 0x0FCD80     # ROM $7CD80: Axel's race palette (OBJ palette 4 on the menus)


def write_data(rom):
    scr, purple = panels(rom)
    p = g._rom_addr(PANELS)
    assert set(rom[p:p + 5 * 0x800]) == {0xFF}
    for k, m in enumerate(scr):
        rom[p + k * 0x800:p + (k + 1) * 0x800] = b"".join(w.to_bytes(2, "little") for w in m)
    tiles, _ = dim_icon_tiles()
    d = g._rom_addr(DIM_TILES)
    assert set(rom[d:d + len(tiles)]) == {0xFF}
    rom[d:d + len(tiles)] = tiles
    q = g._rom_addr(PURPLE)
    for s, row in enumerate(purple):
        rom[q + 14 * s:q + 14 * s + 14] = b"".join(w.to_bytes(2, "little") for w in row)
    h = dim_hue_table()
    d = g._rom_addr(DIM_HUE)
    assert set(rom[d:d + len(h)]) == {0xFF}
    rom[d:d + len(h)] = h
    return scr


def apply(rom, log=print):
    write_graphics(rom, log)
    write_data(rom)
    soff = lorom(0x00, sv.NMI_STUB)
    assert bytes(rom[soff:soff + 4]) == bytes([0x20, 0x70, 0x84, 0x22])
    next_nmi = int.from_bytes(rom[soff + 4:soff + 7], "little")
    vb = lorom(0x00, VIEW_BANK_HOOK)
    assert rom[vb] == 0x22, "taxi_gfx's view-bank hook"
    view_bank_code = int.from_bytes(rom[vb + 1:vb + 4], "little")
    # attract_demo.py's car lookup (the demo's car while it runs, else $52), from its hook
    gc = lorom(0x12, 0xE14E)
    assert rom[gc] == 0x22, "attract_demo's car-reader hook"
    get_car = int.from_bytes(rom[gc + 1:gc + 4], "little")
    code, labels = program(next_nmi, view_bank_code, get_car)
    assert labels["title"] == CODE_ADDR, "sound_test.py calls the title routine here"
    base = lorom(CODE_BANK, CODE_ADDR)
    assert all(b == 0xFF for b in rom[base:base + len(code)]), "bank $13 isn't free there"
    assert CODE_ADDR + len(code) <= 0xFF00
    rom[base:base + len(code)] = code

    def jsl(label):
        return bytes([0x22]) + (CODE_BANK << 16 | labels[label]).to_bytes(3, "little")

    def jml(label):
        return bytes([0x5C]) + (CODE_BANK << 16 | labels[label]).to_bytes(3, "little")
    rom[soff + 4:soff + 7] = (CODE_BANK << 16 | labels["nmi"]).to_bytes(3, "little")
    rom[vb + 1:vb + 4] = (CODE_BANK << 16 | labels["viewbank"]).to_bytes(3, "little")
    # the race
    _hook(rom, HOOK_TILES, jsl("bank8") + bytes.fromhex("8d0443ea"))
    _hook(rom, HOOK_LIVES, jsl("bank8") + bytes.fromhex("8d0443"))
    _hook(rom, HOOK_JUMP, jsl("jump") + bytes([0xEA] * 7))
    _hook(rom, DRIFT_READ, jsl("drift") + bytes([0xEA] * 3))
    # the car select
    _hook(rom, HOOK_SETUP, jsl("setup") + bytes([0xEA] * 4))
    cur = (jsl("cursor") + bytes([0x90, 0x10, 0x86, 0x5A]) + jsl("setcar")
           + bytes.fromhex("4b205b8020b68a20ea886b"))
    assert len(cur) == 0x8658 - 0x8641
    _hook(rom, HOOK_CURSOR, cur + bytes([0xEA] * (len(HOOK_CURSOR[2]) - len(cur))))
    _hook(rom, HOOK_SCROLL, jsl("scroll") + bytes([0xEA] * 14))
    _hook(rom, HOOK_SPRITE_Y, jsl("spritey") + bytes([0xEA] * 2))
    _hook(rom, HOOK_YESNO, jsl("yespos"))
    # the Master ending
    _hook(rom, HOOK_MASTER, jml("master") + bytes([0xEA] * 4))
    log(f"sedan: car select fifth row, title cheat, Master flag, race hooks and hue cycle; "
        f"{len(code)} bytes at ${CODE_BANK:02X}:{CODE_ADDR:04X}")




def preview(path=None, scale=4):
    """The race poses at a few hues."""
    register()
    old = g.CAR
    g.use_car(NAME)
    imgs = g.player_images()
    g.use_car(old)
    rows = []
    for h in (0.0, 0.17, 0.33, 0.5, 0.67, 0.83):
        pal = [(0, 0, 0)] + [c for c in hue_palette(h)[1:]]
        pal[0] = (40, 40, 48)
        row = [np.array(pal, np.uint8)[imgs[n]] for n in ("lean1", "lean2", "lean3", "hard", "slide", "drift")]
        row = [np.pad(r, ((2, 2), (2, 2), (0, 0)), constant_values=40) for r in row]
        h_ = max(r.shape[0] for r in row)
        rows.append(np.concatenate([np.pad(r, ((0, h_ - r.shape[0]), (0, 0), (0, 0)), constant_values=40) for r in row], 1))
    w = max(r.shape[1] for r in rows)
    sheet = np.concatenate([np.pad(r, ((0, 0), (0, w - r.shape[1]), (0, 0)), constant_values=40) for r in rows], 0)
    path = path or os.path.join(ROOT, "out", "sedan_poses.png")
    Image.fromarray(sheet).resize((sheet.shape[1] * scale, sheet.shape[0] * scale), Image.NEAREST).save(path)
    return path


if __name__ == "__main__":
    print(preview())
