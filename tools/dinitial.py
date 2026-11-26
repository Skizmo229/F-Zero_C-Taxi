"""Dinitial: an AE86 Trueno, white over black (a downloaded OBJ model: ct_models.OBJ_CARS), an
eighth car, unlocked by winning all three leagues on Expert or harder (or with the sedan), on
the car select's second page between Bie-Bar and the sedan (sedan.py has the code: the car
select, the race hooks, its palette). A drift car: wide turns (the lowest turn rate of the
four) with the most slide, the lightest, low power and a 445 km/h top speed (sedan_stats.py).

Graphics: through taxi_gfx's pipeline as an extra car, like the bike (taxi_gfx.EXTRA_CARS);
its tail lights' lenses are drawn in a blue marker and become entry 7, which the game pulses:
its race tiles in bank BANK (a copy of $08 redrawn), car-select views in VIEW_BANKS, the
rest in DATA. Its palette is fitted to its own pictures (taxi_gfx.fit_palette, 14 colours);
entry 7 stays the game's pulsing red, unused. A closed coupe: no driver.

    python tools/ct_models.py turntable dinitial    # dinitial_turntable.png (the pictures' source)
"""
import numpy as np

import taxi_gfx as g

NAME = "dinitial"
BANK = 0x28                     # its race tiles, views, icons (a copy of bank $08, redrawn)
VIEW_BANKS = (0x29, 0x2A)       # its views (the player's machine in a race, as at the finish), normal and pre-mirrored
MENU_BANKS = (0x3C, 0x3D)       # its car-select spin's views (taxi_gfx.spin_rgba), the same two
DATA = 0x2B8000                 # bank $2B: the rest
DRIFT_INDEX = 0x07              # its drift tiles: DRIFT_TILES + 0x200 * index ($13:8E00)
DRIFT = g.DRIFT_TILES + 0x200 * DRIFT_INDEX
JUMP = DATA + 0x200             # its jump view (0x180)
RACE_PAL = DATA + 0x380         # its race palette (0x20)
MENU_PAL = DATA + 0x3A0         # its menu palette (0x20)
STAT_TILES = DATA + 0x1800      # its panel's own tiles (sedan_stats.py; sedan.STAT_RUNS)
DIM_TILES = DATA + 0x3800       # its dim icon in the car select's list (15 BG tiles; sedan.py)
PAGE2 = 0x2C8000                # bank $2C: the car select's second-page screens (sedan.py)

_palette = None


def _quantize(img):
    """RGBA (alpha 0..1) -> indices: the nearest of the fitted colours (not 7, the game's)."""
    lab = g._lab(img[..., :3])
    d = ((lab[..., None, :] - g._pal_lab()[None, None]) ** 2).sum(-1)
    d[..., g.TAIL - 1] = np.inf
    idx = d.argmin(-1) + 1
    idx = np.where(_tail(img[..., 0], img[..., 1], img[..., 2]), g.TAIL, idx)   # the lenses
    return np.where(img[..., 3] >= 0.5, idx, 0).astype(np.uint8)


def _tail(r, gr, b):
    """Its tail lights' lenses: their marker is blue (ct_models.OBJ_CARS), the car white."""
    return b - np.maximum(r, gr) > 30            # (nothing else on it is blue: the edges count)


def register():
    global _palette
    entry = dict(bank=BANK, view_banks=VIEW_BANKS, menu_banks=MENU_BANKS, palette=None, quantize=_quantize,
                 driver=False, tail=_tail, drift=g._rom_addr(DRIFT), jump=g._rom_addr(JUMP),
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
    assert set(rom[dr:dr + 0x200]) == {0xFF}, "Dinitial's drift tiles' space isn't free"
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
    log(f"dinitial: bank ${BANK:02X} ({len(g.POSES)} race poses, {len(rv)} views, {len(sv)} far views, "
        f"icons, lives), views in ${VIEW_BANKS[0]:02X}/${VIEW_BANKS[1]:02X}")


def preview(path=None, scale=6):
    """The race poses in the game's colours -> out/dinitial_poses.png."""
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
    path = path or os.path.join(g.ROOT if hasattr(g, "ROOT") else ".", "out", "dinitial_poses.png")
    Image.fromarray(sheet).resize((w * scale, 40 * scale), Image.NEAREST).save(path)
    return path


if __name__ == "__main__":
    print(preview())
