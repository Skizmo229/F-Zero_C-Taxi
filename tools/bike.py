"""The bike taxi: Crazy Taxi's pedicab with Axel riding it (ct_models.BIKE / RIDER), a sixth
car, unlocked by winning all three leagues in any class (or with the sedan), first on the car
select's second page, before the sedan (sedan.py has the code: the car select, the race hooks,
its palette). It handles with the worst of every vehicle's values (sedan_stats.py).

Graphics: through taxi_gfx's pipeline as an extra car, like the sedan (taxi_gfx.EXTRA_CARS):
its race tiles in bank BANK (a copy of $08 redrawn), car-select views in VIEW_BANKS, the
rest in DATA. Its palette is fitted to its own pictures as the taxis' are (taxi_gfx.fit_palette:
14 colours by k-means, the rider weighted up); entry 7 stays the game's pulsing red, unused.
The rider is drawn into the bike's pictures (he sits on the centre line, so the hardware's
mirrored right turns don't move him), so it has no separate driver sprite.

    python tools/ct_models.py turntable bike    # bike_turntable.png (the pictures' source)
"""
import numpy as np

import taxi_gfx as g

NAME = "bike"
BANK = 0x20                     # its race tiles, views, icons (a copy of bank $08, redrawn)
VIEW_BANKS = (0x21, 0x22)       # its views (the player's machine in a race, as at the finish), normal and pre-mirrored
MENU_BANKS = (0x38, 0x39)       # its car-select spin's views (taxi_gfx.spin_rgba), the same two
DATA = 0x238000                 # bank $23: the rest
DRIFT_INDEX = 0x2F              # its drift tiles: DRIFT_TILES + 0x200 * index ($13:DE00)
DRIFT = g.DRIFT_TILES + 0x200 * DRIFT_INDEX
JUMP = DATA + 0x200             # its jump view (0x180)
RACE_PAL = DATA + 0x380         # its race palette (0x20)
MENU_PAL = DATA + 0x3A0         # its menu palette (0x20)
PANEL = DATA + 0x1000           # its car-select panel (a BG2 screen, 0x800; sedan.py)
STAT_TILES = DATA + 0x1800      # its panel's own tiles (sedan_stats.py; sedan.STAT_RUNS)
ARROWS = DATA + 0x1C00          # the car select's page arrows: down, up (2 BG tiles)
DIM_TILES = DATA + 0x3800       # its dim icon in the car select's list (15 BG tiles; sedan.py)
GREEN_TILES = DATA + 0x4800     # the league menu's letters: each row's, in each class's colour (sedan.py; 0xC80)
GREEN_ROWS = DATA + 0x3E00      # the three names' tile numbers, pointing at their rows' letters
CLASS_TILES = DATA + 0x5800     # the class name's letters in each class's colour (sedan.py; 0x300)
ORIG3 = DATA + 0x3000           # the game's own fourth-row screen (BG2, 0x800): the four-row
                                # car select's, put back when the cursor leaves the bike's page

_palette = None


def _quantize(img):
    """RGBA (alpha 0..1) -> indices: the nearest of the fitted colours (not 7, the game's)."""
    lab = g._lab(img[..., :3])
    d = ((lab[..., None, :] - g._pal_lab()[None, None]) ** 2).sum(-1)
    d[..., g.TAIL - 1] = np.inf
    idx = d.argmin(-1) + 1
    return np.where(img[..., 3] >= 0.5, idx, 0).astype(np.uint8)


def register():
    global _palette
    entry = dict(bank=BANK, view_banks=VIEW_BANKS, menu_banks=MENU_BANKS, palette=None, quantize=_quantize,
                 driver=False, drift=g._rom_addr(DRIFT), jump=g._rom_addr(JUMP),
                 race_pal=g._rom_addr(RACE_PAL), menu_pal=g._rom_addr(MENU_PAL))
    g.EXTRA_CARS[NAME] = entry
    if _palette is None:
        old = g.CAR
        g.use_car(NAME)
        _palette = g.fit_palette()
        g.use_car(old)
    entry["palette"] = _palette


def palette():
    register()
    return _palette


def write_graphics(rom, log=print):
    """Bank BANK (from a copy of $08), its view banks, drift tiles, jump view, palettes."""
    register()
    src, dst = g.lorom(0x08, 0x8000), g.lorom(BANK, 0x8000)
    assert set(rom[dst:dst + 0x8000]) == {0xFF}, f"bank ${BANK:02X} isn't free"
    rom[dst:dst + 0x8000] = rom[src:src + 0x8000]
    for b in VIEW_BANKS:
        o = g.lorom(b, 0x8000)
        assert set(rom[o:o + 0x8000]) == {0xFF}, f"bank ${b:02X} isn't free"
    d = g._rom_addr(DATA)
    assert set(rom[d:d + 0x8000]) == {0xFF}, "the data bank isn't free"
    dr = g._rom_addr(DRIFT)
    assert set(rom[dr:dr + 0x200]) == {0xFF}, "the bike's drift tiles' space isn't free"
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
    log(f"bike: bank ${BANK:02X} ({len(g.POSES)} race poses, {len(rv)} views, {len(sv)} far views, "
        f"icons, lives), views in ${VIEW_BANKS[0]:02X}/${VIEW_BANKS[1]:02X}")


def preview(path=None, scale=6):
    """The race poses in the game's colours -> out/bike_poses.png."""
    import os
    from PIL import Image
    register()
    old = g.CAR
    g.use_car(NAME)
    pal = g.snes_pal()
    pics = []
    for name, (f, _) in g.POSES.items():
        box = (g.WIDE.get(name, 48), 32)
        img = g.pose_image(f, max_w=box[0], box=box, src=g.no_driver(f))
        q = g.quantize(img)
        rgb = np.zeros(q.shape + (3,), np.uint8) + np.array([44, 44, 52], np.uint8)
        for i in range(1, 16):
            if pal[i]:
                rgb[q == i] = pal[i]
        pics.append(rgb)
    g.use_car(old)
    w = sum(p.shape[1] + 8 for p in pics)
    sheet = np.zeros((40, w, 3), np.uint8) + np.array([30, 30, 36], np.uint8)
    x = 4
    for p in pics:
        sheet[4:36, x:x + p.shape[1]] = p
        x += p.shape[1] + 8
    path = path or os.path.join(g.ROOT if hasattr(g, "ROOT") else ".", "out", "bike_poses.png")
    Image.fromarray(sheet).resize((w * scale, 40 * scale), Image.NEAREST).save(path)
    return path


if __name__ == "__main__":
    print(preview())
