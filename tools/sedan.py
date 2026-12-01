"""The unlockable fifth car, the R-Bow Rider: Crazy Taxi's traffic sedan (ct_models.TRAFFIC, the generic cars'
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
  scroll. It has four cars a page: the game's own four, then a second page with the ones of
  P2_CARS that are unlocked: the bike (bike.py: all three leagues won, any class), Bie-Bar
  (biebar.py: all three on Standard or harder), Dinitial (dinitial.py: on Expert or harder)
  and the sedan (always last).
  The setup ($03:85DC, after the game decodes its maps) uploads the page arrows and the
  second page's dim icons (the sedan's: BG tiles $1A0-$1AE in BG palette 1's spare entries
  9-15, the font only uses 0-7; the bike's: $1B0-$1BE in palette 0's 8-15; Bie-Bar's:
  $1C0-$1CE in palette 4; Dinitial's: $1D0-$1DE in palette 5), and a second-page screen
  (PAGE2_SCREENS) takes the fourth row's
  while its row is chosen (the NMI swaps 2 KB; leaving puts the game's own back, bike.ORIG3).
  The cursor ($03:8641) allows rows 4-5 and sets $52 and the flags; the scroll ($03:8AB9),
  the car's y ($03:8AF6) and the YES/NO position ($03:887B) know the second page; the
  car-select views come from $1D/$1E
  (taxi_gfx's view-bank hook); the highlighted car's palette (OBJ 4) and the header box's
  colours cycle too.
* the title's init (sound_test.py) clears the flag and the second page's state.
"""
import colorsys
import os
import sys

import numpy as np
from PIL import Image

import taxi_gfx as g

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

NAME = "sedan"
BANK = 0x1C                     # its race tiles, views, icons (a copy of bank $08, redrawn)
VIEW_BANKS = (0x1D, 0x1E)       # its views, normal and pre-mirrored (taxi_gfx.write_view_banks):
                                # the player's machine in a race (as at the finish)
MENU_BANKS = (0x36, 0x37)       # its car-select spin's views, the same two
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
        bank=BANK, view_banks=VIEW_BANKS, menu_banks=MENU_BANKS, palette=hue_palette(BASE_HUE), quantize=quantize,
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
import bike
import biebar
import dinitial

CODE_BANK, CODE_ADDR = 0x2D, 0x8000    # (a bank of its own: with four extra cars it outgrew $13:C200)
SEDAN, SEDAN_VALUE = st.SEDAN_FLAG, 0xA7     # the sedan is the chosen car ($52 says Axel's)
HUE_ON, HUE_ON_VALUE = st.SEDAN_HUE_ON, 0x6B  # a race with it has started (cleared on the title)
HUE_PHASE = 0x7EFFE6            # the hue's clock (a word): the step (0..HUES-1) in its high byte
HUE_STEP = HUE_PHASE + 1
TRAFFIC_STEP = 0x7EFFD1         # the traffic's hue for this race (picked at its start)
CHEAT_POS, CHEAT = 0x7EFFE8, 0x7EFFE9        # the title code's progress; "SD" once entered
CHEAT_VALUE = b"SD"
MENU5, MENU5_VALUE = st.SEDAN_MENU5, 0x35    # the car select has a second page (cleared on the title)
P2MASK = 0x7EFFC1               # which second-page cars it has (bits by P2_CARS; set by the setup)
# ($7E:FFC0-$FFC2: the extra cars' flags and this, in WRAM the game and the title never touch:
# options.py's state runs $FFD2-$FFDC)
PANEL_WANT, PANEL_HAVE, HUE_DIRTY, TEMP = 0x7EFFEC, 0x7EFFED, 0x7EFFEE, 0x7EFFEF
FLY, FLY_VALUE = st.MASTER_FLY, st.MASTER_FLY_VALUE   # the Master ending's flyover (flyover.py)
MASTER = 0x700200               # save RAM: bit per league whose Master ending was reached, and
MASTER_CHECK = 0x700201         # its complement (unused by the game; garbage on a new save)
CLEARED = 0x38                  # MASTER's bits for each league won in any class (Knight $08,
                                # Queen $10, King $20; the Master bits << 3): all three, the bike
STANDARD = 0x700202             # save RAM: bit per league won on Standard or harder (1, 2, 4), and
STANDARD_CHECK = 0x700203       # its complement: all three (or Master there), Bie-Bar
EXPERT = 0x700204               # save RAM: bit per league won on Expert or Master (1, 2, 4), and
EXPERT_CHECK = 0x700205         # its complement: all three (or Master there), Dinitial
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
# Which palette a generic car gets: the game spawns them as the race goes and gave each the
# low bit of a countdown ($10BE), so they alternated 0, 1, 0, 1 (2 only for an occasional
# kind, $00:E1BE; 3 is another kind's, $E1D5). Its two spawn paths now take the next of 0, 1, 2
# from a counter of their own (TRAFFIC_CYCLE), so all three colours come round in turn and two
# cars spawned one after the other never match. (The rival taxis' spawns share the store and
# keep their own palettes, 4-7.)
TRAFFIC_CYCLE = 0x7EFFC3
HOOK_TRAFFIC_PAL = [(0x00, 0xE090, bytes.fromhex("0a9d410c")),     # ASL; STA $0C41,x
                    (0x00, 0xE19C, bytes.fromhex("0a9d410c"))]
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
# a league won, any class: the ending's first step, before it splits on the class ($57)
HOOK_CLEARED = (0x03, 0x9B9F, bytes.fromhex("a557c902"))           # LDA $57; CMP #$02
# The league menu's class row: its last class ($00: 2 EXPERT, or 3 MASTER when the league's
# bits ($03:9C0D + league $90) are all set in $7F:49FA, the game's Master unlock). The cheat
# (L R L R L R on the title) unlocks MASTER in every league too (2026-12-01, the user's
# request), for the session like the sedan.
HOOK_CLASS_MAX = (0x03, 0x87E7, bytes.fromhex("a002a690affa497f3f0d9c03df0d9c03d001c88400"))
                                 # LDY #2; LDX $90; LDA $7F:49FA; AND/CMP $03:9C0D,x; BNE; INY; STY $00
VIEW_BANK_HOOK = 0xF2EE          # bank $00: taxi_gfx's JSL to the view-bank routine
ROWS = [0, 2, 1, 3] + [0] * 4   # list row -> $52 (the second page's cars: Axel's car underneath)
# The car select has four cars a page (the game's own 40-pixel pitch). The first page is the
# game's own four rows; the second has the unlocked ones of P2_CARS, in that order (the sedan
# is always the last car, so a car added later goes before it), from row 4. Its rows' cars
# come from the unlocked set (P2MASK) by table. The second page is one screen per set and
# chosen row (PAGE2_SCREENS: the list blank but for its marker, the others' dim icons and an
# up arrow; the stats under the car's name), which takes the fourth row's screen (the NMI
# swaps 2 KB) and puts the game's own back (bike.ORIG3) for the first page.
P2_CARS = ["bike", "biebar", "dinitial", "sedan"]
# The sets there can be: the unlocks are a ladder (a league won on Expert was won on Standard
# and at all; Master in all three brings everything), and the setup makes the set one of these
# even for a save that isn't (a Standard bit alone still brings the bike).
P2_SETS = [1, 3, 7, 15]
PAGE2 = dinitial.PAGE2          # the screens, 0x800 each (PAGE2_SCREENS order)
# the highlighted car's bottom y on the second page (the first's is the game's, $03:8B0A)
PAGE2_Y = [76, 116, 156, 196]


def page2_cars(mask):
    return [c for k, c in enumerate(P2_CARS) if mask >> k & 1]


# (set, chosen row on the page, its cars) for each screen
PAGE2_SCREENS = [(m, i, page2_cars(m)) for m in P2_SETS for i in range(len(page2_cars(m)))]


def screens_of(car):
    """The second-page screens with `car` chosen (ROM addresses, for sedan_stats)."""
    return [PAGE2 + 0x800 * k for k, (_, i, cars) in enumerate(PAGE2_SCREENS) if cars[i] == car]

# The page arrows are one BG tile (ARROW_TILE, V-flipped for up), in the marker's colours (BG
# palette 0: 1 the background, 2-4 the marker's).
BIKE, BIKE_VALUE = st.BIKE_FLAG, st.BIKE_VALUE
BIEBAR, BIEBAR_VALUE = st.BIEBAR_FLAG, st.BIEBAR_VALUE
DINITIAL, DINITIAL_VALUE = st.DINITIAL_FLAG, st.DINITIAL_VALUE
ARROW_TILE = 0x1AF              # after the sedan's dim icon; the car select uses neither
ARROW = ["14444441", "14322341", "11433411", "11144111", "11111111", "11111111", "11111111",
         "11111111"]
# The down arrow is in BG1 (the list's frame: see-through over the list, rows 6-23, opaque
# elsewhere; it goes in row 25, under the bottom row's highlighted car, which reaches y 199),
# in all four of its screens; the panel swap takes it off for the second page and puts it
# back (ARROW_WORDS: the arrow, the frame's blank); the up arrow goes in BG1's row 4.
ARROW_ROW, ARROW_COL, ARROW_UP_ROW = 25, 6, 3
ARROW_WORDS = bike.ARROWS + 0x20
ARROW_BG1 = [s * 0x400 + ARROW_ROW * 32 + ARROW_COL for s in range(4)]   # BG1 map word addresses
ARROW_UP_BG1 = [s * 0x400 + 4 * 32 + ARROW_COL for s in range(4)]      # the up arrow's: row 4,
                                                                    # above the list (BG1 opaque)
ARROW_PEND = 0x7EFFFE           # the swap's arrow change, done the next frame (1 on, 2 off): the
                                # panel and its tiles fill that frame's vblank
# The headers, in the header font (A-P $00-$0F, Q-Z $20-$29; each bottom half $10 on), with
# HYPHEN (a tile pair of its own: BG $1BF over $1CF, an E's top bar) and None for a space.
HYPHEN = 0x1BF
HYPHEN_TILES = ["11111111"] * 7 + ["23333321"], ["35555531", "33333331"] + ["11111111"] * 6


def header(text):
    out = []
    for ch in text:
        if ch == " ":
            out.append(None)
        elif ch == "-":
            out.append(HYPHEN)
        else:
            k = ord(ch) - 65
            out.append(k if k < 16 else 0x20 + k - 16)
    return out


HEADER_BIKE = header("BIKE")
HEADER_BIEBAR = header("BIE-BAR")
HEADER_DINITIAL = header("DINITIAL")
DINITIAL_HEADER_COLOURS = [(250, 250, 250), (170, 170, 182), (92, 92, 104)]
BIEBAR_HEADER_COLOURS = [(255, 150, 205), (230, 70, 150), (140, 30, 90)]   # BG palette 0 colours 3-5
BIKE_HEADER_COLOURS = [(240, 160, 70), (200, 110, 50), (130, 64, 30)]   # BG palette 0 colours 3-5
DIM_TILES = 0x1FB800            # the sedan's dim list icon: 15 BG tiles (BG $1A0-$1AE, VRAM $4A00)
DIM_HUE = 0x1FBB00              # HUES x 3 words: BG palette 1 entries 13-15, the dim icon's paint
DIM_TILE0, DIM_VRAM = 0x1A0, 0x4A00
# the bike's dim list icon: 15 BG tiles (BG $1B0-$1BE: sprite tiles $B0-$BE, which the car
# select doesn't use), in BG palette 0's entries 8-15 (the frame uses 0-7)
BIKE_DIM_TILE0, BIKE_DIM_VRAM, BIKE_DIM_PAL = 0x1B0, 0x4B00, 0
# Bie-Bar's: BG $1C0-$1CE, in BG palette 4 (Axel's dim icon's, which the second page doesn't
# show): the panel swap puts its menu colours there for the second page and Axel's back
BIEBAR_DIM_TILE0, BIEBAR_DIM_VRAM, BIEBAR_DIM_PAL = 0x1C0, 0x4C00, 4
AXEL_MENU_PAL = 0x0EE180        # ROM $76180 (taxi_gfx.MENU_PALETTE): BG palette 4, Axel's dim icon
# Dinitial's: BG $1D0-$1DE, in BG palette 5 (the next taxi's dim icon's, $761A0), likewise
DINITIAL_DIM_TILE0, DINITIAL_DIM_VRAM, DINITIAL_DIM_PAL = 0x1D0, 0x4D00, 5
PAL5_MENU = 0x0EE1A0
# The league menu (the car select's next step, in the frame's map: screen 1, the names in rows
# 11, 13 and 15 from column 16) shows each league won in the colour of the hardest class it
# was won in: Beginner green, Standard blue, Expert red, Master gold (2026-12-01, at the
# user's request; it had been gold for Master and green for the rest). The game picks a
# name's colour by its words' high bytes (palette 2 the chosen league, 3 the others), writing
# only those; so a won league's letters point at coloured copies of the font. Each row has
# tiles of its own (from LEAGUE_TILE0, its letters in order: 25 for the three; in none of
# the car select's maps, and under $100, as the high byte holds a tile's top bits), and the
# car select's setup uploads them in the row's class's colour. Four colours of every letter
# wouldn't fit there (44 tiles). The font's colours 1 (black) and 2 (the highlight) stay the
# game's own; its 3 and 4 (the letters' body, light and dark) go to 8 + 2 * class and the one
# after, in palettes 2 and 3.
LEAGUE_ROWS, LEAGUE_COL, LEAGUE_LEN = (11, 13, 15), 16, 13
LEAGUE_TILE0, LEAGUE_TILE_END = 0xE0, 0xF9     # $E0-$F8, then the class's (the class names use the free letters below)
FONT_A = 0x77868                # ROM: the font, 3 bits a pixel, 24 bytes a tile: BG $AF (A) on, by tile number
# each class's two shades (the font's 3 and 4), SNES 0-31: palette 2 (the chosen league),
# palette 3 (the others)
CLASS_COLOURS = [([(15, 31, 18), (9, 26, 6)], [(11, 18, 11), (8, 15, 8)]),     # Beginner: green (the box's)
                 ([(10, 18, 31), (5, 10, 28)], [(9, 12, 20), (6, 8, 16)]),     # Standard: blue
                 ([(31, 11, 9), (25, 4, 4)], [(20, 10, 9), (16, 6, 6)]),       # Expert: red
                 ([(31, 25, 6), (22, 15, 2)], [(17, 14, 6), (13, 10, 3)])]     # Master: gold
# The class under the leagues (BEGINNER, STANDARD, EXPERT, MASTER) shows in its own colour
# too, as the colours' key (2026-12-01, the user's request). When the class changes, the game
# ($03:89C4, the class in $5A) queues the class's 8 map words (ROM CLASS_TABLE + 16 * class:
# tile numbers, palette 2) for its NMI's VRAM queue ($0420, 8 bytes an entry: VRAM address,
# source, its bank, size; $9F the count). The table's tile numbers now point at six tiles of
# the class's own (CLASS_SLOTS, its letters in order of first use), and the hook queues the
# class's letters in its colour into them as well. The car select's setup puts BEGINNER's
# there, the class the menu opens on.
CLASS_TABLE = 0x038A09
CLASS_SLOTS = (0xF9, 0xFA, 0xFB, 0xFC, 0xFD, 0xDC)     # free like the leagues' ($DC: filler after the font's Z)
CLASS_MAP = 0x400 + 21 * 32 + 16                        # the class's map words in VRAM (8)
HOOK_CLASS = (0x03, 0x89C4, bytes.fromhex("08e230a55a"))   # PHP; SEP #$30; LDA $5A
DIM_FIXED = {9: (36, 32, 36), 10: (62, 70, 88), 11: (112, 118, 132), 12: (190, 196, 206)}
DIM_MAP = {1: 9, 2: 12, 3: 13, 4: 13, 5: 14, 6: 14, 8: 15, 7: 15, 9: 10, 10: 11, 11: 12, 12: 12,
           13: 10, 14: 10, 15: 15}
HEADER = header("R-BOW RIDER")  # the sedan's name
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
    """-> the second page's BG2 screens (word lists, PAGE2_SCREENS order); from the game's
    first-row screen, the list emptied."""
    bg2 = decode_map(rom, 0x7B8B0)
    assert len(bg2) == 4096
    base = list(bg2[:1024])
    blank = 0x00FF
    dim = lambda pal, t0: [[(pal << 10) | (t0 + 5 * y + x) for x in range(5)] for y in range(3)]
    dims = {"sedan": dim(1, DIM_TILE0), "bike": dim(BIKE_DIM_PAL, BIKE_DIM_TILE0),
            "biebar": dim(BIEBAR_DIM_PAL, BIEBAR_DIM_TILE0),
            "dinitial": dim(DINITIAL_DIM_PAL, DINITIAL_DIM_TILE0)}
    names = {"sedan": HEADER, "bike": HEADER_BIKE, "biebar": HEADER_BIEBAR,
             "dinitial": HEADER_DINITIAL}
    out = []
    for _, row, cars in PAGE2_SCREENS:
        m = list(base)
        for r in range(3, 26):
            for c in range(12):
                m[r * 32 + c] = blank
        m[(7 + 5 * row) * 32 + 2], m[(8 + 5 * row) * 32 + 2] = 0x003A, 0x003B   # the marker
        m[ARROW_UP_ROW * 32 + ARROW_COL] = 0x8000 | ARROW_TILE                 # back up
        for k, car in enumerate(cars):
            if k != row:
                for y in range(3):
                    for x in range(5):
                        m[(6 + 5 * k + y) * 32 + 4 + x] = dims[car][y][x]
        for c in range(15, 28):         # the header: the car's name in place of AXEL
            for r in (4, 5):
                if m[r * 32 + c] not in (0x003D, 0x803E, 0xC03E):
                    m[r * 32 + c] = blank
        name = names[cars[row]]
        assert len(name) <= 12
        x0 = 16 + (12 - len(name)) // 2
        for i, t in enumerate(name):
            if t is not None:
                m[4 * 32 + x0 + i] = t
                m[5 * 32 + x0 + i] = t + 0x10
        out.append(m)
    return out


def biebar_dim(car=biebar):
    """-> Bie-Bar's (or Dinitial's) dim list icon's 15 tiles (its own colours: its menu
    palette, which choosing a second-page row puts in BG palette 4 (5))."""
    car.register()
    old = g.CAR
    g.use_car(car.NAME)
    big, _ = g.icon_images()
    g.use_car(old)
    rows = g.tiles_of(big)
    return b"".join(g.enc4(t) for r in rows for t in r)


def dim_icon_tiles():
    old = g.CAR
    g.use_car(NAME)
    big, _ = g.icon_images()
    g.use_car(old)
    q = np.vectorize(lambda v: DIM_MAP.get(int(v), 0))(big).astype(np.uint8)
    rows = g.tiles_of(q)                # 3 rows of 5
    return b"".join(g.enc4(t) for r in rows for t in r), q


_bike_dim = None


def bike_dim():
    """-> (the bike's dim list icon's 15 tiles, its 8 colours for BG palette 2's entries 8-15):
    its big icon's eight commonest colours (the rest to the nearest of them), dimmed."""
    global _bike_dim
    if _bike_dim is None:
        bike.register()
        old = g.CAR
        g.use_car(bike.NAME)
        big, _ = g.icon_images()
        pal = g.palette()
        g.use_car(old)
        idx, n = np.unique(big[big > 0], return_counts=True)
        keep = [int(i) for i in idx[np.argsort(-n)][:8]]
        rgb = lambda i: np.array(pal[i], float)
        near = {int(i): min(range(len(keep)), key=lambda j: ((rgb(i) - rgb(keep[j])) ** 2).sum())
                for i in idx}
        q = np.vectorize(lambda v: 0 if v == 0 else 8 + near[int(v)])(big).astype(np.uint8)
        rows = g.tiles_of(q)
        tiles = b"".join(g.enc4(t) for r in rows for t in r)
        cols = [tuple(v * g.MENU_DIM for v in pal[i]) for i in keep]
        cols += [cols[-1]] * (8 - len(cols))
        _bike_dim = (tiles, cols)
    return _bike_dim


def league_font(rom=None):
    """-> (each row's letters in each class's colour (4bpp; row after row, and in a row class
    after class), the three names' tile numbers (LEAGUE_LEN bytes a row, its letters pointing
    at its own tiles), each row's (first tile, letter count))."""
    global _league
    if rom is not None:
        bg1 = decode_map(rom, 0x7B2B0)
        rows = [[bg1[1024 + r * 32 + LEAGUE_COL + c] & 0x3FF for c in range(LEAGUE_LEN)]
                for r in LEAGUE_ROWS]
        tiles, names, slots, first = [], b"", [], LEAGUE_TILE0
        for row in rows:
            letters = sorted({t for t in row if t != 0xFF})
            assert all(t == 0xAF or 0xC4 <= t <= 0xDB for t in letters), letters
            for cls in range(len(CLASS_COLOURS)):
                tiles += [g.enc4(font_tile(rom, t, cls)) for t in letters]
            names += bytes(first + letters.index(t) if t != 0xFF else 0xFF for t in row)
            slots.append((first, len(letters)))
            first += len(letters)
        assert first <= LEAGUE_TILE_END, first
        _league = (b"".join(tiles), names, slots)
    return _league


_league = None


def font_tile(rom, t, cls):
    """The game's font's tile t (BG $AF-$DB) in the class's colour: its colours 1 (black) and
    2 (the highlight) kept, 3 and 4 (the body) -> 8 + 2 * class and the one after."""
    assert 0xAF <= t <= 0xDB, hex(t)
    src = FONT_A + 24 * (t - 0xAF)
    img = np.zeros((8, 8), np.uint8)
    for y in range(8):
        for x in range(8):
            b = 7 - x
            v = (rom[src + 2 * y] >> b & 1) | (rom[src + 2 * y + 1] >> b & 1) << 1 \
                | (rom[src + 16 + y] >> b & 1) << 2
            assert v <= 4
            img[y, x] = v if v < 3 else 8 + 2 * cls + v - 3
    return img


def class_font(rom=None):
    """-> (each class's letters in its colour: six tiles a class, CLASS_SLOTS' order (a
    five-letter name's sixth is the free tiles' fill, colour 1); the class table's new tile
    numbers, 8 a class). Reads the game's own table, so it runs before the table is patched."""
    global _class
    if rom is not None:
        t0 = g._rom_addr(CLASS_TABLE)
        tiles, nums = [], []
        for cls in range(len(CLASS_COLOURS)):
            word = [rom[t0 + 16 * cls + 2 * i] for i in range(8)]
            assert all(rom[t0 + 16 * cls + 2 * i + 1] == 0x08 for i in range(8))
            letters = []
            for t in word:
                if t != 0xFF and t not in letters:
                    letters.append(t)
            assert len(letters) <= len(CLASS_SLOTS), word
            for i in range(len(CLASS_SLOTS)):
                img = font_tile(rom, letters[i], cls) if i < len(letters) else np.ones((8, 8), np.uint8)
                tiles.append(g.enc4(img))
            nums.append(bytes(CLASS_SLOTS[letters.index(t)] if t != 0xFF else 0xFF for t in word))
        _class = (b"".join(tiles), nums)
    return _class


_class = None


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
    # classmax (8-bit, in place of $03:87E7-$87FB): the class row's last class in $00 (and Y)
    # and the league in X, as the game leaves them; MASTER with the cheat or the game's unlock
    a += ["classmax:", ("LDX", "dp", 0x90),
          ("LDA", "long", CHEAT), ("CMP", "imm", CHEAT_VALUE[0]), ("BNE", "cmgame"),
          ("LDA", "long", CHEAT + 1), ("CMP", "imm", CHEAT_VALUE[1]), ("BEQ", "cm3"),
          "cmgame:", ("db", bytes.fromhex("affa497f3f0d9c03df0d9c03")),   # the game's test (as above)
          ("BEQ", "cm3"), ("LDA", "imm", 0x02), ("BRA", "cmset"),
          "cm3:", ("LDA", "imm", 0x03),
          "cmset:", ("STA", "dp", 0x00), ("TAY",), ("RTL",)]
    a += ["unlocked:", ("LDA", "long", CHEAT), ("CMP", "imm", CHEAT_VALUE[0]), ("BNE", "usave"),
          ("LDA", "long", CHEAT + 1), ("CMP", "imm", CHEAT_VALUE[1]), ("BEQ", "uyes"),
          "usave:", ("LDA", "long", MASTER), ("EOR", "long", MASTER_CHECK), ("CMP", "imm", 0xFF),
          ("BNE", "uno"), ("LDA", "long", MASTER), ("AND", "imm", 0x07), ("CMP", "imm", 0x07),
          ("BEQ", "uyes"),
          "uno:", ("CLC",), ("RTS",),
          "uyes:", ("SEC",), ("RTS",)]
    # bikeok (8-bit; carry = the bike alone is unlocked): all three leagues won, in any class
    # (a Master bit counts too: one saved before the league bits)
    a += ["bikeok:", ("LDA", "long", MASTER), ("EOR", "long", MASTER_CHECK), ("CMP", "imm", 0xFF),
          ("BNE", "uno"), ("LDA", "long", MASTER), ("ASL A",), ("ASL A",), ("ASL A",),
          ("ORA", "long", MASTER), ("AND", "imm", CLEARED), ("CMP", "imm", CLEARED),
          ("BNE", "uno"),
          ("SEC",), ("RTS",)]
    # pinkok (8-bit; carry = Bie-Bar is unlocked): all three leagues won on Standard or harder
    # (a Master bit counts too)
    a += ["pinkok:", ("LDA", "long", STANDARD), ("EOR", "long", STANDARD_CHECK), ("CMP", "imm", 0xFF),
          ("BEQ", "pkst"), ("LDA", "imm", 0x00), ("BRA", "pkor"),
          "pkst:", ("LDA", "long", STANDARD),
          "pkor:", ("STA", "long", TEMP),
          ("LDA", "long", MASTER), ("EOR", "long", MASTER_CHECK), ("CMP", "imm", 0xFF), ("BNE", "pkno"),
          ("LDA", "long", MASTER), ("ORA", "long", TEMP), ("STA", "long", TEMP),
          "pkno:", ("LDA", "long", TEMP), ("AND", "imm", 0x07), ("CMP", "imm", 0x07), ("BNE", "pkn"),
          ("SEC",), ("RTS",),
          "pkn:", ("CLC",), ("RTS",)]
    # dinok (8-bit; carry = Dinitial is unlocked): all three leagues won on Expert or Master
    a += ["dinok:", ("LDA", "long", EXPERT), ("EOR", "long", EXPERT_CHECK), ("CMP", "imm", 0xFF),
          ("BEQ", "dkst"), ("LDA", "imm", 0x00), ("BRA", "dkor"),
          "dkst:", ("LDA", "long", EXPERT),
          "dkor:", ("STA", "long", TEMP),
          ("LDA", "long", MASTER), ("EOR", "long", MASTER_CHECK), ("CMP", "imm", 0xFF), ("BNE", "dkno"),
          ("LDA", "long", MASTER), ("ORA", "long", TEMP), ("STA", "long", TEMP),
          "dkno:", ("LDA", "long", TEMP), ("AND", "imm", 0x07), ("CMP", "imm", 0x07), ("BNE", "dkn"),
          ("SEC",), ("RTS",),
          "dkn:", ("CLC",), ("RTS",)]
    # --- the car select's setup (in place of $5A = table[$52]), after the maps are decoded
    # leagues (8-bit): each won league in its hardest class's colour (Master: the sedan's bit;
    # Expert: Dinitial's; Standard: Bie-Bar's; any class: the bike's, CLEARED)
    # (first, on any save: the classes' colours, and BEGINNER in its colour, the class name's
    # first look: its letters into its slots and the table's words for it)
    a += ["leagues:"]
    pal = {}
    for cls, (chosen, others) in enumerate(CLASS_COLOURS):
        for p, cols in ((2, chosen), (3, others)):
            for k, c in enumerate(cols):
                pal[16 * p + 8 + 2 * cls + k] = g.rgb15(tuple(v * 8 for v in c))
    for e, w in pal.items():
        a += [("LDA", "imm", w & 0xFF), ("STA", "long", 0x7E0500 + 2 * e),
              ("LDA", "imm", w >> 8), ("STA", "long", 0x7E0500 + 2 * e + 1)]
    run = 32 * (len(CLASS_SLOTS) - 1)                       # $F9-$FD, then $DC
    assert CLASS_SLOTS[:-1] == tuple(range(CLASS_SLOTS[0], CLASS_SLOTS[0] + len(CLASS_SLOTS) - 1))
    a += dma(bike.CLASS_TILES, BG_CHR + 16 * CLASS_SLOTS[0], run)
    a += dma(bike.CLASS_TILES + run, BG_CHR + 16 * CLASS_SLOTS[-1], 32)
    a += dma(CLASS_TABLE, CLASS_MAP, 16)
    a += [("LDA", "long", MASTER), ("EOR", "long", MASTER_CHECK), ("CMP", "imm", 0xFF),
          ("BEQ", "lgok"), ("RTS",),
          "lgok:"]
    for k in range(len(LEAGUE_ROWS)):
        a += [("LDX", "imm", 4 * k + 3), ("LDA", "long", MASTER), ("AND", "imm", 0x01 << k), ("BNE", f"lgo{k}"),
              ("LDA", "long", EXPERT), ("EOR", "long", EXPERT_CHECK), ("CMP", "imm", 0xFF), ("BNE", f"lgs{k}"),
              ("LDX", "imm", 4 * k + 2), ("LDA", "long", EXPERT), ("AND", "imm", 0x01 << k), ("BNE", f"lgo{k}"),
              f"lgs{k}:", ("LDA", "long", STANDARD), ("EOR", "long", STANDARD_CHECK), ("CMP", "imm", 0xFF),
              ("BNE", f"lgb{k}"),
              ("LDX", "imm", 4 * k + 1), ("LDA", "long", STANDARD), ("AND", "imm", 0x01 << k), ("BNE", f"lgo{k}"),
              f"lgb{k}:", ("LDX", "imm", 4 * k), ("LDA", "long", MASTER), ("AND", "imm", 0x08 << k),
              ("BEQ", f"lgn{k}"),
              f"lgo{k}:", ("JSR", "abs", "lgrow"),
              f"lgn{k}:"]
    a += [("LDA", "imm", 0x80), ("STA", "long", 0x002115), ("RTS",)]
    # lgrow (8-bit; X = row * 4 + class): the row's letters in the class's colour into its
    # tiles, then its names' low bytes pointing at them
    a += ["lgrow:", ("LDA", "imm", 0x80), ("STA", "long", 0x002115),
          ("LDA", "longx", "lgtvl"), ("STA", "long", 0x002116), ("LDA", "longx", "lgtvh"), ("STA", "long", 0x002117),
          ("LDA", "imm", 0x01), ("STA", "long", 0x004300), ("LDA", "imm", 0x18), ("STA", "long", 0x004301),
          ("LDA", "longx", "lgtsl"), ("STA", "long", 0x004302), ("LDA", "longx", "lgtsh"), ("STA", "long", 0x004303),
          ("LDA", "imm", bike.GREEN_TILES >> 16), ("STA", "long", 0x004304),
          ("LDA", "longx", "lgtnl"), ("STA", "long", 0x004305), ("LDA", "longx", "lgtnh"), ("STA", "long", 0x004306),
          ("LDA", "imm", 0x01), ("STA", "long", 0x00420B),
          ("LDA", "imm", 0x00), ("STA", "long", 0x002115),            # the names: low bytes only
          ("LDA", "longx", "lgmvl"), ("STA", "long", 0x002116), ("LDA", "longx", "lgmvh"), ("STA", "long", 0x002117),
          ("LDA", "imm", 0x00), ("STA", "long", 0x004300), ("LDA", "imm", 0x18), ("STA", "long", 0x004301),
          ("LDA", "longx", "lgmsl"), ("STA", "long", 0x004302), ("LDA", "longx", "lgmsh"), ("STA", "long", 0x004303),
          ("LDA", "imm", bike.GREEN_ROWS >> 16), ("STA", "long", 0x004304),
          ("LDA", "imm", LEAGUE_LEN), ("STA", "long", 0x004305), ("LDA", "imm", 0x00), ("STA", "long", 0x004306),
          ("LDA", "imm", 0x01), ("STA", "long", 0x00420B), ("RTS",)]
    # its tables, by row * 4 + class: the tiles' VRAM address, the letters' source and size;
    # the names' VRAM address and source
    _, _, slots = league_font()
    ncls = len(CLASS_COLOURS)
    assert ncls == 4
    tv, ts, tn, mv, ms = [], [], [], [], []
    done = 0
    for k, (t0, n) in enumerate(slots):
        for cls in range(ncls):
            tv.append(BG_CHR + 16 * t0)
            ts.append(bike.GREEN_TILES + 32 * (done + cls * n))
            tn.append(32 * n)
            mv.append(0x400 + LEAGUE_ROWS[k] * 32 + LEAGUE_COL)
            ms.append(bike.GREEN_ROWS + LEAGUE_LEN * k)
        done += ncls * n
    assert all(x >> 16 == bike.GREEN_TILES >> 16 for x in ts) and all(x >> 16 == bike.GREEN_ROWS >> 16 for x in ms)
    lo, hi = (lambda v: bytes(x & 0xFF for x in v)), (lambda v: bytes((x >> 8) & 0xFF for x in v))
    a += ["lgtvl:", ("db", lo(tv)), "lgtvh:", ("db", hi(tv)), "lgtsl:", ("db", lo(ts)), "lgtsh:", ("db", hi(ts)),
          "lgtnl:", ("db", lo(tn)), "lgtnh:", ("db", hi(tn)), "lgmvl:", ("db", lo(mv)), "lgmvh:", ("db", hi(mv)),
          "lgmsl:", ("db", lo(ms)), "lgmsh:", ("db", hi(ms))]
    # --- the class changed (in place of $03:89C4's start; 8-bit after): the game's queue entry
    # for the class's words, and two more for its letters in its colour ($F9-$FD, $DC). Leaves
    # DB 0, as the game's MVN did.
    ents = b""
    for cls in range(len(CLASS_COLOURS)):
        src = bike.CLASS_TILES + 6 * 32 * cls
        for vram, s, size in ((CLASS_MAP, CLASS_TABLE + 16 * cls, 16),
                              (BG_CHR + 16 * CLASS_SLOTS[0], src, run),
                              (BG_CHR + 16 * CLASS_SLOTS[-1], src + run, 32)):
            ents += vram.to_bytes(2, "little") + (s & 0xFFFF).to_bytes(2, "little") + bytes([s >> 16, 0]) \
                + size.to_bytes(2, "little")
    a += ["clsq:", ("PHP",), ("SEP", "imm", 0x30), ("LDA", "imm", 0x00), ("PHA",), ("PLB",),
          ("LDA", "dp", 0x5A), ("AND", "imm", 0x03), ("TAX",), ("LDA", "longx", "cls24"), ("TAX",),
          ("LDY", "imm", 0x00),
          "clsl:", ("LDA", "longx", "clsent"), ("STA", "absy", 0x0420), ("INX",), ("INY",),
          ("CPY", "imm", 24), ("BNE", "clsl"),
          ("LDA", "imm", 0x03), ("STA", "dp", 0x9F),
          ("PLP",), ("RTL",),
          "cls24:", ("db", bytes([0, 24, 48, 72])), "clsent:", ("db", ents)]
    a += ["setup:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "imm", 0x00), ("STA", "long", SEDAN), ("STA", "long", HUE_DIRTY),
          ("STA", "long", FLY), ("STA", "long", BIKE), ("STA", "long", ARROW_PEND),
          ("STA", "long", BIEBAR), ("STA", "long", DINITIAL),
          ("LDX", "dp", 0x52), ("LDA", "longx", 0x03867B), ("STA", "dp", 0x5A),
          ("JSR", "abs", "leagues"),
          ("LDA", "imm", 0x0F), ("STA", "long", P2MASK),     # the sedan: all four
          ("JSR", "abs", "unlocked"), ("BCS", "sset"),
          ("LDA", "imm", 0x00), ("STA", "long", P2MASK),     # else the ladder's highest step
          ("JSR", "abs", "bikeok"), ("BCC", "snobk"), ("LDA", "imm", 0x01), ("STA", "long", P2MASK),
          "snobk:", ("JSR", "abs", "pinkok"), ("BCC", "snopk"), ("LDA", "imm", 0x03), ("STA", "long", P2MASK),
          "snopk:", ("JSR", "abs", "dinok"), ("BCC", "sset"), ("LDA", "imm", 0x07), ("STA", "long", P2MASK),
          "sset:", ("LDA", "long", P2MASK), ("BNE", "spage2"),
          ("STA", "long", MENU5), ("PLP",), ("RTL",),
          # a second page: its dim icons (in BG palettes 0, 1 and 4's spare entries), the
          # hyphen, the arrows
          "spage2:", ("LDA", "imm", MENU5_VALUE), ("STA", "long", MENU5)]
    a += dma(DIM_TILES, DIM_VRAM, 15 * 32) + dma(bike.DIM_TILES, BIKE_DIM_VRAM, 15 * 32)
    a += dma(biebar.DIM_TILES, BIEBAR_DIM_VRAM, 15 * 32) + dma(dinitial.DIM_TILES, DINITIAL_DIM_VRAM, 15 * 32)
    a += dma(biebar.HYPHEN, BG_CHR + 16 * HYPHEN, 32) + dma(biebar.HYPHEN + 32, BG_CHR + 16 * (HYPHEN + 0x10), 32)
    pal = {16 + e: g.rgb15(tuple(v * g.MENU_DIM for v in c)) for e, c in DIM_FIXED.items()}
    pal.update({16 * BIKE_DIM_PAL + 8 + j: g.rgb15(c) for j, c in enumerate(bike_dim()[1])})
    for e, w in pal.items():
        a += [("LDA", "imm", w & 0xFF), ("STA", "long", 0x7E0500 + 2 * e),
              ("LDA", "imm", w >> 8), ("STA", "long", 0x7E0500 + 2 * e + 1)]
    a += [("LDA", "imm", 0x03), ("STA", "long", PANEL_WANT), ("STA", "long", PANEL_HAVE)]
    a += dma(bike.ARROWS, BG_CHR + 16 * ARROW_TILE, 32)
    for w in ARROW_BG1:                     # the down arrow under the first page's list
        a += dma(ARROW_WORDS, w, 2)
    a += [("PLP",), ("RTL",)]
    # --- the cursor (state 1, 8-bit): carry set and X = the new row if it moved
    a += ["cursor:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "imm", 0x03), ("STA", "long", TEMP),
          ("LDA", "long", MENU5), ("CMP", "imm", MENU5_VALUE), ("BNE", "cmax"),
          ("LDA", "long", P2MASK), ("TAX",), ("LDA", "longx", "p2n"),       # and the second page's
          ("CLC",), ("ADC", "imm", 0x03), ("STA", "long", TEMP),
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
    # setcar (X = the row): $52, the second-page cars' flags, which panel screen 3 shows
    # (PANEL_WANT: 3 the game's own, 4 on a second-page screen's number + 4)
    pal4 = lambda src, n=BIEBAR_DIM_PAL: [("REP", "imm", 0x20)] + [x for e in range(1, 16) for x in (
        ("LDA", "long", src + 2 * e), ("STA", "long", 0x7E0500 + 2 * (16 * n + e)))] + \
        [("SEP", "imm", 0x20)]
    # (BG palette 4: Bie-Bar's dim icon's colours on the second page, Axel's on the first, in
    # the buffer here rather than in the NMI, whose swap fills its vblank; the flags before
    # PANEL_WANT, so the NMI never sees the new screen with the old car)
    a += ["setcar:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "longx", "rows"), ("STA", "dp", 0x52),
          ("LDA", "imm", 0x00), ("STA", "long", BIKE), ("STA", "long", SEDAN), ("STA", "long", BIEBAR),
          ("STA", "long", DINITIAL),
          ("CPX", "imm", 0x04), ("BCC", "scp1"), ("JMP", "abs", "scp2"), "scp1:"]
    a += pal4(AXEL_MENU_PAL) + pal4(PAL5_MENU, DINITIAL_DIM_PAL)
    a += [("LDA", "imm", 0x01), ("STA", "long", HUE_DIRTY),
          ("LDA", "imm", 0x03), ("STA", "long", PANEL_WANT), ("PLP",), ("RTL",),
          "scp2:", ("TXA",), ("SEC",), ("SBC", "imm", 0x04), ("STA", "long", TEMP),
          ("LDA", "long", P2MASK), ("ASL A",), ("ASL A",), ("CLC",), ("ADC", "long", TEMP), ("TAX",),
          ("LDA", "longx", "p2car"), ("BEQ", "scbk"), ("CMP", "imm", 0x01), ("BEQ", "scpk"),
          ("CMP", "imm", 0x02), ("BEQ", "scdn"),
          ("LDA", "imm", SEDAN_VALUE), ("STA", "long", SEDAN), ("BRA", "scwant"),
          "scdn:", ("LDA", "imm", DINITIAL_VALUE), ("STA", "long", DINITIAL), ("BRA", "schd"),
          "scbk:", ("LDA", "imm", BIKE_VALUE), ("STA", "long", BIKE), ("BRA", "schd"),
          "scpk:", ("LDA", "imm", BIEBAR_VALUE), ("STA", "long", BIEBAR),
          "schd:", ("LDA", "imm", 0x01), ("STA", "long", HUE_DIRTY),
          "scwant:"]
    a += pal4(biebar.MENU_PAL) + pal4(dinitial.MENU_PAL, DINITIAL_DIM_PAL)
    a += [("LDA", "longx", "p2scr"), ("CLC",), ("ADC", "imm", 0x04), ("STA", "long", PANEL_WANT),
          ("PLP",), ("RTL",)]
    # scroll (8-bit): BG2's screen for the row (the second page's share the fourth's)
    a += ["scroll:", ("LDX", "dp", 0x5A), ("CPX", "imm", 0x04), ("BCC", "scok"), ("LDX", "imm", 0x03),
          "scok:", ("LDA", "longx", 0x038AD1), ("STA", "dp", 0x7A), ("STZ", "dp", 0x79),
          ("LDA", "longx", 0x038AD5), ("STA", "dp", 0x7C), ("STZ", "dp", 0x7B), ("RTL",)]
    # spritey (16-bit A on entry): the highlighted car's bottom y for the row
    a += ["spritey:", ("PHP",), ("SEP", "imm", 0x20), ("LDX", "dp", 0x5A),
          ("CPX", "imm", 0x04), ("BCS", "sypage"),
          ("LDA", "longx", 0x038B0A), ("PLP",), ("RTL",),
          "sypage:", ("LDA", "longx", "p2y"), ("PLP",), ("RTL",)]   # the second page's
    # yespos (8-bit): X = the row's YES/NO position index (the second page's: the fourth's screen)
    a += ["yespos:", ("LDA", "dp", 0x5A), ("CMP", "imm", 0x04), ("BCC", "ypok"), ("LDA", "imm", 0x03),
          "ypok:", ("ASL A",), ("TAX",), ("RTL",)]
    # viewbank (as taxi_gfx's, DB = $02): the bank of a machine's views. With an extra car
    # chosen: on the menus ($54 = 1) its menu banks (the spin); in a race, for the player's own
    # machine (car 0: the extra cars ride on Axel's, and the rivals are the other three), its
    # view banks (the finish draws the player's car with them); any other machine is a taxi.
    # Normal or pre-mirrored by the flip flag $24, as taxi_gfx's.
    extras = [(DINITIAL, DINITIAL_VALUE, dinitial), (BIEBAR, BIEBAR_VALUE, biebar),
              (BIKE, BIKE_VALUE, bike), (SEDAN, SEDAN_VALUE, sys.modules[__name__])]
    a += ["viewbank:"]
    for k, (flag, value, m) in enumerate(extras):
        a += [("LDA", "long", flag), ("CMP", "imm", value), ("BNE", f"vbx{k}"),
              ("LDA", "dp", 0x54), ("CMP", "imm", 0x01), ("BEQ", f"vbm{k}"),
              ("LDA", "longx", 0x7E1131), ("BEQ", f"vbr{k}"), ("JMP", "abs", "vbtx"),
              f"vbr{k}:", ("LDA", "imm", m.VIEW_BANKS[1]), ("BIT", "dp", 0x24), ("BMI", f"vbs{k}"),
              ("LDA", "imm", m.VIEW_BANKS[0]), ("BRA", f"vbs{k}"),
              f"vbm{k}:", ("LDA", "imm", m.MENU_BANKS[1]), ("BIT", "dp", 0x24), ("BMI", f"vbs{k}"),
              ("LDA", "imm", m.MENU_BANKS[0]),
              f"vbs{k}:", ("STA", "long", 0x7E0AF0), ("RTL",),
              f"vbx{k}:"]
    a += [("JMP", "abs", "vborig"),
          "vbset:", ("STA", "long", 0x7E0AF0), ("RTL",),
          # a taxi: on the menus its menu banks (the spin at one scale, taxi_gfx.MENU_BANK;
          # flipped: MENU_FLIP_BANK, as the race's)
          "vborig:", ("LDA", "dp", 0x54), ("CMP", "imm", 0x01), ("BNE", "vbtx"),
          ("LDA", "longx", 0x7E1131), ("CLC",), ("ADC", "imm", g.MENU_BANK),
          ("BIT", "dp", 0x24), ("BPL", "vbset"), ("ADC", "imm", g.MENU_FLIP_BANK - g.MENU_BANK),
          ("BRA", "vbset"),
          "vbtx:", ("JML", "long", view_bank_code)]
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
    # cleared: a league won (the ending's first step, any class): its bit for the bike's unlock
    a += ["cleared:", ("PHP",), ("SEP", "imm", 0x30),
          ("LDA", "long", MASTER), ("EOR", "long", MASTER_CHECK), ("CMP", "imm", 0xFF), ("BEQ", "clok"),
          ("LDA", "imm", 0x00), ("STA", "long", MASTER),
          "clok:", ("LDA", "dp", 0x90), ("AND", "imm", 0x03), ("TAX",),
          ("LDA", "longx", "bits"), ("ASL A",), ("ASL A",), ("ASL A",),
          ("ORA", "long", MASTER), ("STA", "long", MASTER),
          ("EOR", "imm", 0xFF), ("STA", "long", MASTER_CHECK),
          ("LDA", "dp", 0x57), ("BEQ", "cldone"),          # Standard or harder: Bie-Bar's bit
          ("LDA", "long", STANDARD), ("EOR", "long", STANDARD_CHECK), ("CMP", "imm", 0xFF), ("BEQ", "clsok"),
          ("LDA", "imm", 0x00), ("STA", "long", STANDARD),
          "clsok:", ("LDA", "long", STANDARD), ("ORA", "longx", "bits"), ("STA", "long", STANDARD),
          ("EOR", "imm", 0xFF), ("STA", "long", STANDARD_CHECK),
          ("LDA", "dp", 0x57), ("CMP", "imm", 0x02), ("BCC", "cldone"),   # Expert (or Master): Dinitial's
          ("LDA", "long", EXPERT), ("EOR", "long", EXPERT_CHECK), ("CMP", "imm", 0xFF), ("BEQ", "cleok"),
          ("LDA", "imm", 0x00), ("STA", "long", EXPERT),
          "cleok:", ("LDA", "long", EXPERT), ("ORA", "longx", "bits"), ("STA", "long", EXPERT),
          ("EOR", "imm", 0xFF), ("STA", "long", EXPERT_CHECK),
          "cldone:", ("PLP",), ("LDA", "dp", 0x57), ("CMP", "imm", 0x02), ("JML", "long", 0x839BA3)]
    # trafpal (8-bit, X the machine; as ASL / STA $0C41,x at the spawns): the next palette
    # (A is the game's choice: 0 or 1 for a generic car; a rival taxi comes here too, with 4-7,
    # its own palette, which is kept)
    a += ["trafpal:", ("CMP", "imm", 0x04), ("BCC", "tfgen"),
          ("ASL A",), ("STA", "longx", 0x7E0C41), ("RTL",),
          "tfgen:", ("LDA", "long", TRAFFIC_CYCLE), ("INC A",), ("CMP", "imm", 0x03), ("BCC", "tfok"),
          ("LDA", "imm", 0x00),
          "tfok:", ("STA", "long", TRAFFIC_CYCLE), ("ASL A",), ("STA", "longx", 0x7E0C41), ("RTL",)]
    # drvcar (8-bit, as attract_demo's car reader in the driver sprite's routine): the driver's
    # table, 4 for Bie-Bar (Gena; taxi_gfx.DRIVER_EXTRA)
    a += ["drvcar:", ("LDA", "long", BIEBAR), ("CMP", "imm", BIEBAR_VALUE), ("BNE", "dvo"),
          ("LDA", "imm", 0x04), ("RTL",),
          "dvo:", ("JML", "long", get_car)]
    # race start: bank8 (8-bit A): the bank of the player's race tiles and lives icon
    a += ["bank8:", ("LDA", "dp", 0x51),
          "b8mod:", ("CMP", "imm", HUES), ("BCC", "b8m"), ("SBC", "imm", HUES), ("BRA", "b8mod"),
          "b8m:", ("STA", "long", TRAFFIC_STEP),
          ("LDA", "long", SEDAN), ("CMP", "imm", SEDAN_VALUE), ("BNE", "b8n"),
          ("LDA", "imm", HUE_ON_VALUE), ("STA", "long", HUE_ON),
          ("LDA", "imm", BANK), ("RTL",),
          "b8n:", ("LDA", "long", BIKE), ("CMP", "imm", BIKE_VALUE), ("BNE", "b8p"),
          ("LDA", "imm", HUE_ON_VALUE), ("STA", "long", HUE_ON),
          ("LDA", "imm", bike.BANK), ("RTL",),
          "b8p:", ("LDA", "long", DINITIAL), ("CMP", "imm", DINITIAL_VALUE), ("BNE", "b8q"),
          ("LDA", "imm", HUE_ON_VALUE), ("STA", "long", HUE_ON),
          ("LDA", "imm", dinitial.BANK), ("RTL",),
          "b8q:", ("LDA", "long", BIEBAR), ("CMP", "imm", BIEBAR_VALUE), ("BNE", "b8t"),
          ("LDA", "imm", HUE_ON_VALUE), ("STA", "long", HUE_ON),
          ("LDA", "imm", biebar.BANK), ("RTL",),
          "b8t:", ("LDA", "long", 0x000052), ("ORA", "imm", 0x08), ("RTL",)]
    # drift (16-bit A): the drift loader's car index
    a += ["drift:", ("LDA", "long", SEDAN), ("AND", "imm16", 0x00FF), ("CMP", "imm16", SEDAN_VALUE),
          ("BNE", "drb"), ("LDA", "imm16", DRIFT_INDEX), ("RTL",),
          "drb:", ("LDA", "long", BIKE), ("AND", "imm16", 0x00FF), ("CMP", "imm16", BIKE_VALUE),
          ("BNE", "drp"), ("LDA", "imm16", bike.DRIFT_INDEX), ("RTL",),
          "drp:", ("LDA", "long", DINITIAL), ("AND", "imm16", 0x00FF), ("CMP", "imm16", DINITIAL_VALUE),
          ("BNE", "drq"), ("LDA", "imm16", dinitial.DRIFT_INDEX), ("RTL",),
          "drq:", ("LDA", "long", BIEBAR), ("AND", "imm16", 0x00FF), ("CMP", "imm16", BIEBAR_VALUE),
          ("BNE", "drn"), ("LDA", "imm16", biebar.DRIFT_INDEX), ("RTL",),
          "drn:", ("JSL", "long", get_car), ("AND", "imm16", 0x0003), ("RTL",)]   # (the demo's car in the demo)
    # jump (16-bit A, as at $F15B): the jump view's source
    a += ["jump:", ("LDA", "long", SEDAN), ("AND", "imm16", 0x00FF), ("CMP", "imm16", SEDAN_VALUE),
          ("BNE", "jn"),
          ("LDA", "imm16", JUMP >> 16), ("STA", "abs", 0x0AF0),
          ("LDA", "imm16", JUMP & 0xFFFF), ("STA", "abs", 0x0AF8), ("RTL",),
          "jn:", ("LDA", "long", BIKE), ("AND", "imm16", 0x00FF), ("CMP", "imm16", BIKE_VALUE),
          ("BNE", "jt"),
          ("LDA", "imm16", bike.JUMP >> 16), ("STA", "abs", 0x0AF0),
          ("LDA", "imm16", bike.JUMP & 0xFFFF), ("STA", "abs", 0x0AF8), ("RTL",),
          "jt:", ("LDA", "long", DINITIAL), ("AND", "imm16", 0x00FF), ("CMP", "imm16", DINITIAL_VALUE),
          ("BNE", "ju"),
          ("LDA", "imm16", dinitial.JUMP >> 16), ("STA", "abs", 0x0AF0),
          ("LDA", "imm16", dinitial.JUMP & 0xFFFF), ("STA", "abs", 0x0AF8), ("RTL",),
          "ju:", ("LDA", "long", BIEBAR), ("AND", "imm16", 0x00FF), ("CMP", "imm16", BIEBAR_VALUE),
          ("BNE", "jg"),
          ("LDA", "imm16", biebar.JUMP >> 16), ("STA", "abs", 0x0AF0),
          ("LDA", "imm16", biebar.JUMP & 0xFFFF), ("STA", "abs", 0x0AF8), ("RTL",),
          "jg:", ("db", bytes.fromhex("ad52000aa8b96af18df80a")), ("RTL",)]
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
          ("LDA", "long", BIEBAR), ("CMP", "imm", BIEBAR_VALUE), ("BNE", "nrdn"),
          ("JSR", "abs", "pinkrace"), ("JMP", "abs", "nout"),
          "nrdn:", ("LDA", "long", DINITIAL), ("CMP", "imm", DINITIAL_VALUE), ("BNE", "nrbk"),
          ("JSR", "abs", "dinirace"), ("JMP", "abs", "nout"),
          "nrbk:", ("LDA", "long", BIKE), ("CMP", "imm", BIKE_VALUE), ("BNE", "nskip"),
          ("JSR", "abs", "bikerace"), ("JMP", "abs", "nout"),
          "nskip:", ("JMP", "abs", "nout"),
          "non:", ("JSR", "abs", "hue4"), ("JMP", "abs", "nout")]
    # the menus with a second page: the panel swap, the dim icon's paint, the sedan's hue
    a += ["nmenu:", ("LDA", "long", ARROW_PEND), ("BNE", "narrgo"), ("JMP", "abs", "narrok"),
          "narrgo:", ("CMP", "imm", 0x01), ("BEQ", "narron"), ("JMP", "abs", "narroff"),
          "narron:"]
    a += [x for w in ARROW_BG1 for x in dma(ARROW_WORDS, w, 2, ch=2)]           # the first page:
    a += [x for w in ARROW_UP_BG1 for x in dma(ARROW_WORDS + 2, w, 2, ch=2)]    # down, not up
    a += [("JMP", "abs", "narrdone"), "narroff:"]
    a += [x for w in ARROW_BG1 for x in dma(ARROW_WORDS + 2, w, 2, ch=2)]       # the second:
    a += [x for w in ARROW_UP_BG1 for x in dma(ARROW_WORDS + 4, w, 2, ch=2)]    # up, not down
    a += ["narrdone:", ("LDA", "imm", 0x00), ("STA", "long", ARROW_PEND),
          "narrok:", ("LDA", "long", PANEL_WANT), ("CMP", "long", PANEL_HAVE), ("BNE", "nswap"),
          ("JMP", "abs", "npanel"),
          "nswap:", ("STA", "long", PANEL_HAVE), ("CMP", "imm", 0x03), ("BNE", "np2"),
          ("JMP", "abs", "np1"),
          # a second-page screen: by its number, from the tables; the chosen car's stat tiles
          "np2:", ("SEC",), ("SBC", "imm", 0x04), ("TAX",),
          ("LDA", "imm", 0x80), ("STA", "long", 0x002115),
          ("LDA", "imm", 0x00), ("STA", "long", 0x002116), ("LDA", "imm", 0x1C), ("STA", "long", 0x002117),
          ("LDA", "imm", 0x01), ("STA", "long", 0x004320), ("LDA", "imm", 0x18), ("STA", "long", 0x004321),
          ("LDA", "longx", "sclo"), ("STA", "long", 0x004322),
          ("LDA", "longx", "schi"), ("STA", "long", 0x004323),
          ("LDA", "longx", "scbn"), ("STA", "long", 0x004324),
          ("LDA", "imm", 0x00), ("STA", "long", 0x004325), ("LDA", "imm", 0x08), ("STA", "long", 0x004326),
          ("LDA", "imm", 0x04), ("STA", "long", 0x00420B)]
    def stat_tiles(src):
        out, off = [], 0
        for first, n in STAT_RUNS:
            out += dma(src + off, BG_CHR + 16 * first, 32 * n, ch=2)
            off += 32 * n
        return out
    arrows = lambda on: [("LDA", "imm", 1 if on else 2), ("STA", "long", ARROW_PEND)]
    a += arrows(False)
    a += [("LDA", "long", SEDAN), ("CMP", "imm", SEDAN_VALUE), ("BNE", "nstb"),
          ("JMP", "abs", "nsts")]
    a += ["nstb:", ("LDA", "long", BIKE), ("CMP", "imm", BIKE_VALUE), ("BEQ", "nstbk"),
          ("JMP", "abs", "nstp"), "nstbk:"]
    a += stat_tiles(bike.STAT_TILES) + [("JMP", "abs", "npanel"), "nstp:",
                                        ("LDA", "long", DINITIAL), ("CMP", "imm", DINITIAL_VALUE),
                                        ("BNE", "nstpk"), ("JMP", "abs", "nstd"), "nstpk:"]
    a += stat_tiles(biebar.STAT_TILES) + [("JMP", "abs", "npanel"), "nstd:"]
    a += stat_tiles(dinitial.STAT_TILES) + [("JMP", "abs", "npanel"), "nsts:"]
    a += stat_tiles(STAT_TILES) + [("JMP", "abs", "npanel")]
    # the first page: the game's own fourth-row screen and Gus's tiles, Axel's dim colours
    a += ["np1:"] + arrows(True) + dma(bike.ORIG3, 0x1C00, 0x800, ch=2) + stat_tiles(STAT_GUS)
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
          "nmrest:", ("LDA", "long", BIKE), ("CMP", "imm", BIKE_VALUE), ("BEQ", "nmbike"),
          ("LDA", "long", BIEBAR), ("CMP", "imm", BIEBAR_VALUE), ("BNE", "nmrest3"),
          ("JMP", "abs", "nmpink"),
          "nmrest3:", ("LDA", "long", DINITIAL), ("CMP", "imm", DINITIAL_VALUE), ("BNE", "nmrest2"),
          ("JMP", "abs", "nmdini"),
          "nmrest2:", ("JMP", "abs", "nmaxel"),
          "nmbike:", ("REP", "imm", 0x30)] + \
         [x for e in range(1, 16) for x in (("LDA", "long", bike.MENU_PAL + 2 * e),
                                            ("STA", "abs", 0x0680 + 2 * e))] + \
         [x for k, c in enumerate(BIKE_HEADER_COLOURS) for x in (("LDA", "imm16", g.rgb15(c)),
                                                                 ("STA", "abs", 0x0506 + 2 * k))] + \
         [("SEP", "imm", 0x30), ("LDA", "imm", 0x01), ("STA", "long", HUE_DIRTY), ("JMP", "abs", "nout"),
          "nmdini:", ("REP", "imm", 0x30)] + \
         [x for e in range(1, 16) if e != TAIL for x in (("LDA", "long", dinitial.RACE_PAL + 2 * e),
                                                        ("STA", "abs", 0x0680 + 2 * e))] + \
         [x for k, c in enumerate(DINITIAL_HEADER_COLOURS) for x in (("LDA", "imm16", g.rgb15(c)),
                                                                     ("STA", "abs", 0x0506 + 2 * k))] + \
         [("SEP", "imm", 0x30), ("LDA", "imm", 0x01), ("STA", "long", HUE_DIRTY), ("JMP", "abs", "nout"),
          "nmpink:", ("REP", "imm", 0x30)] + \
         [x for e in range(1, 16) if e != TAIL for x in (("LDA", "long", biebar.RACE_PAL + 2 * e),
                                                        ("STA", "abs", 0x0680 + 2 * e))] + \
         [x for k, c in enumerate(BIEBAR_HEADER_COLOURS) for x in (("LDA", "imm16", g.rgb15(c)),
                                                                   ("STA", "abs", 0x0506 + 2 * k))] + \
         [("SEP", "imm", 0x30), ("LDA", "imm", 0x01), ("STA", "long", HUE_DIRTY), ("JMP", "abs", "nout"),
          "nmaxel:", ("LDA", "long", HUE_DIRTY), ("BEQ", "nout"),
          ("LDA", "imm", 0x00), ("STA", "long", HUE_DIRTY),
          ("REP", "imm", 0x30)]
    for e in range(1, 16):                  # Axel's own palette 4 back (the bike's sets 1 too)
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
    # bikerace (8-bit in, out): the bike's race palette in palette 4, both copies (not 7,
    # which the game pulses)
    a += ["bikerace:", ("REP", "imm", 0x30)]
    for e in range(1, 16):
        if e != TAIL:
            a += [("LDA", "long", bike.RACE_PAL + 2 * e), ("STA", "abs", 0x0680 + 2 * e),
                  ("STA", "abs", 0x0780 + 2 * e)]
    a += [("SEP", "imm", 0x30), ("RTS",)]
    # pinkrace: Bie-Bar's race palette in palette 4, both copies (as bikerace)
    a += ["pinkrace:", ("REP", "imm", 0x30)]
    for e in range(1, 16):
        if e != TAIL:
            a += [("LDA", "long", biebar.RACE_PAL + 2 * e), ("STA", "abs", 0x0680 + 2 * e),
                  ("STA", "abs", 0x0780 + 2 * e)]
    a += [("SEP", "imm", 0x30), ("RTS",)]
    # dinirace: Dinitial's race palette in palette 4, both copies (as bikerace)
    a += ["dinirace:", ("REP", "imm", 0x30)]
    for e in range(1, 16):
        if e != TAIL:
            a += [("LDA", "long", dinitial.RACE_PAL + 2 * e), ("STA", "abs", 0x0680 + 2 * e),
                  ("STA", "abs", 0x0780 + 2 * e)]
    a += [("SEP", "imm", 0x30), ("RTS",)]
    # the second page's tables: by set (4 a set), each row's car and screen; by set, its
    # count; by row, the car's y; by screen, its address
    p2car, p2scr, p2n = bytearray([0xFF] * 64), bytearray([0xFF] * 64), bytearray(16)
    for k, (m, i, cars) in enumerate(PAGE2_SCREENS):
        p2car[4 * m + i] = P2_CARS.index(cars[i])
        p2scr[4 * m + i] = k
        p2n[m] = len(cars)
    addrs = [PAGE2 + 0x800 * k for k in range(len(PAGE2_SCREENS))]
    assert len(ROWS) == 4 + len(P2_CARS), "a row for each second-page car"
    a += ["code:", ("db", bytes(CHEAT_CODE)), "rows:", ("db", bytes(ROWS)),
          "bits:", ("db", bytes([1, 2, 4, 0])),
          "p2car:", ("db", bytes(p2car)), "p2scr:", ("db", bytes(p2scr)), "p2n:", ("db", bytes(p2n)),
          "p2y:", ("db", bytes([0] * 4 + PAGE2_Y)),
          "sclo:", ("db", bytes(x & 0xFF for x in addrs)), "schi:", ("db", bytes((x >> 8) & 0xFF for x in addrs)),
          "scbn:", ("db", bytes(x >> 16 for x in addrs))]
    return assemble(a, CODE_ADDR, CODE_BANK)


PALETTE_ROM_LONG = 0x0FCD80     # ROM $7CD80: Axel's race palette (OBJ palette 4 on the menus)


def write_data(rom):
    scr = panels(rom)
    for k, m in enumerate(scr):
        p = g._rom_addr(PAGE2 + 0x800 * k)
        assert set(rom[p:p + 0x800]) == {0xFF}
        rom[p:p + 0x800] = b"".join(w.to_bytes(2, "little") for w in m)
    for addr, data in ((biebar.DIM_TILES, biebar_dim()), (dinitial.DIM_TILES, biebar_dim(dinitial)),
                       (biebar.HYPHEN, b"".join(g.enc4(np.array([[int(ch) for ch in row] for row in t], np.uint8))
                                                for t in HYPHEN_TILES))):
        d = g._rom_addr(addr)
        assert set(rom[d:d + len(data)]) == {0xFF}
        rom[d:d + len(data)] = data
    o3 = g._rom_addr(bike.ORIG3)          # the game's own fourth-row screen, as it decodes it
    assert set(rom[o3:o3 + 0x800]) == {0xFF}
    rom[o3:o3 + 0x800] = b"".join(w.to_bytes(2, "little") for w in decode_map(rom, 0x7B8B0)[3 * 1024:4 * 1024])
    t = np.array([[int(ch) for ch in row] for row in ARROW], np.uint8)
    a = g._rom_addr(bike.ARROWS)
    rom[a:a + 32] = g.enc4(t)
    rom[a + 0x20:a + 0x26] = b"".join(w.to_bytes(2, "little") for w in (ARROW_TILE, 0x00FF, 0x8000 | ARROW_TILE))
    lt, ln, _ = league_font(rom)
    ct, cn = class_font(rom)
    t0 = g._rom_addr(CLASS_TABLE)
    for cls, nums in enumerate(cn):
        for i, t in enumerate(nums):
            rom[t0 + 16 * cls + 2 * i] = t
    for addr, data in ((bike.GREEN_TILES, lt), (bike.GREEN_ROWS, ln), (bike.CLASS_TILES, ct)):
        d = g._rom_addr(addr)
        assert set(rom[d:d + len(data)]) == {0xFF}
        rom[d:d + len(data)] = data
    bt = bike_dim()[0]
    d = g._rom_addr(bike.DIM_TILES)
    assert set(rom[d:d + len(bt)]) == {0xFF}
    rom[d:d + len(bt)] = bt
    tiles, _ = dim_icon_tiles()
    d = g._rom_addr(DIM_TILES)
    assert set(rom[d:d + len(tiles)]) == {0xFF}
    rom[d:d + len(tiles)] = tiles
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
    assert all(b == 0xFF for b in rom[base:base + len(code)]), "its bank isn't free there"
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
    _hook(rom, HOOK_CLEARED, jml("cleared"))
    _hook(rom, HOOK_CLASS, jsl("clsq") + bytes([0x60]))              # JSL clsq; RTS
    _hook(rom, HOOK_CLASS_MAX, jsl("classmax") + bytes([0xEA] * (len(HOOK_CLASS_MAX[2]) - 4)))
    for h in HOOK_TRAFFIC_PAL:                  # the generic cars' palettes in turn
        _hook(rom, h, jsl("trafpal"))
    # the driver sprite's car: Bie-Bar's table (the reader's JSL, then AND #3 -> #7)
    _hook(rom, (0x12, 0xE14E, bytes([0x22]) + get_car.to_bytes(3, "little") + bytes.fromhex("2903")),
          jsl("drvcar") + bytes.fromhex("2907"))
    log(f"sedan: car select second page, title cheat, Master and league flags, race hooks and hue cycle; "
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
