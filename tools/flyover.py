"""The Master ending's flyover shows the driven car from above.

After the Master class, the ending flies the player's machine over the course, seen from
above: a 16x24 sprite drawn from three 8x8 tiles and their mirror (the left half), at sprite
tile 256 + 3 * car + row ($00:F4E9: the car from $0F51, where the ending saved $52 before
setting it to 0 at $03:9CB2), in sprite palette 4 + car. In the original game those tiles were
the four machines' overhead pictures: car 0's and 1's in the car bank's pieces at $FD40
(uploaded with the race tiles), cars 2's and 3's left from the boot. The hack draws the
taxis' slide pose into those pieces (taxi_gfx.PIECES), and the other two were still the
Golden Fox's and the Fire Stingray's, so the flyover showed pieces of a taxi, or an F-Zero
machine in a taxi's colours.

Now each taxi and the sedan has its own picture from above, rendered from the Crazy Taxi
models (`python tools/flyover.py render` -> overhead_views.png; the build reads that), in the
car's palette, and during the flyover the NMI uploads the driven car's three tiles to where
the game looks for them every frame (96 bytes). The flyover is the Master ending's: $54 = 2,
$58 = 1, and sedan.py's MASTER_FLY flag, set when the ending starts and cleared by the car
select and the title's init (the ending's way back to the title doesn't pass that init, so
the flag can still be set there: the attract demo, which also has $58 = 1, is excluded by its
own flag). The sedan ($0F51 = 0, palette 4) cycles its paint as in a race.

    python tools/flyover.py render     # the renders (needs the game's files, as ct_models)
    python tools/flyover.py preview    # -> out/flyover_views.png, the five sprites
"""
import os
import sys

import numpy as np
from PIL import Image

import ct_models
import taxi_gfx as g
import sound_test as st
from sound_test import assemble, lorom
import sound_viz as sv

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RENDERS = os.path.join(ROOT, "overhead_views.png")
CARS = [0, 1, 2, 3, "sedan", "bike", "biebar", "dinitial"]   # $0F51 order, then the extras
SIZE = 160                                  # each render's square
CAMERA = dict(yaw=180, pitch=90, size=SIZE, scale=2.5, centre=(0, 6, -3),
              light=(0.2, 0.8, 0.6), ambient=0.5, view_light=True)   # straight down, nose up
W, H = 12, 24                               # the car in the sprite (the length squashed 1.5x)

CODE_BANK, CODE_ADDR = 0x23, 0xC000         # the code, then the tiles (96 bytes a car)
TILE_BYTES = 3 * 32
VRAM = 0x5000                               # sprite tile 256 (the second name table)
FLY, FLY_VALUE = st.MASTER_FLY, st.MASTER_FLY_VALUE
SEDAN, SEDAN_VALUE = st.SEDAN_FLAG, 0xA7    # sedan.py's flag
BIKE, BIKE_VALUE = st.BIKE_FLAG, st.BIKE_VALUE   # the bike taxi's (it rides on Axel's car: $0F51 = 0)
BIEBAR, BIEBAR_VALUE = st.BIEBAR_FLAG, st.BIEBAR_VALUE   # Bie-Bar's (Axel's car too)
DINITIAL, DINITIAL_VALUE = st.DINITIAL_FLAG, st.DINITIAL_VALUE   # Dinitial's (the same)
DEMO_ON_VALUE = 0xD7                        # attract_demo.py's: the demo is running


def _model(car):
    return car if car in ("sedan", "bike", "biebar", "dinitial") else g.FZ_CARS[car]


def render():
    """Each car from straight above (no driver), into RENDERS."""
    s = ct_models.Set()
    sheet = Image.new("RGBA", (SIZE * len(CARS), SIZE))
    for i, car in enumerate(CARS):
        name = _model(car)
        s.look = name if name in ct_models.LOOKS else None
        if name == "bike":
            im = ct_models.render(s, s.bike(), **CAMERA)
        elif name in ct_models.OBJ_CARS:
            im = ct_models.render(s, [(me, (0, 0, 0)) for me in ct_models.read_obj(name)], **CAMERA)
        elif name in ct_models.TRAFFIC:
            im = ct_models.render(s, s.traffic(name), paint=ct_models.PAINT, **CAMERA)
        else:
            driver = s.driver(name)
            parts = [p for p in s.car(name) if not any(p[0] is me for me, _ in driver)]
            im = ct_models.render(s, parts, **CAMERA)
        sheet.paste(im, (SIZE * i, 0))
    sheet.save(RENDERS)
    return RENDERS


def _register(car):
    if car == "sedan":
        import sedan
        sedan.register()
    elif car == "bike":
        import bike
        bike.register()
    elif car == "biebar":
        import biebar
        biebar.register()
    elif car == "dinitial":
        import dinitial
        dinitial.register()


def sprite(car):
    """The 24 x 16 palette indices for a car (the left half is what's stored)."""
    sheet = np.asarray(Image.open(RENDERS).convert("RGBA"))
    i = CARS.index(car)
    a = sheet[:, SIZE * i:SIZE * (i + 1)]
    out = np.zeros((H, 16, 4))
    x = (16 - W) // 2
    out[:, x:x + W] = g.shrink(a, W, H)
    _register(car)
    old = g.CAR
    g.use_car(car)
    q = g.quantize(g.symmetric(out))
    g.use_car(old)
    return q


def tiles(car):
    return b"".join(g.enc4(t) for row in g.tiles_of(sprite(car)[:, :8]) for t in row)


def program(next_nmi):
    data = [CODE_ADDR]                      # (filled below: the tiles' addresses)
    a = ["nmi:", ("PHP",), ("SEP", "imm", 0x30), ("BRA", "go"),
         "out:", ("PLP",), ("JML", "long", next_nmi),     # (here: in reach of the tests' branches)
         "go:", ("LDA", "dp", 0x54), ("CMP", "imm", 0x02), ("BNE", "out"),
         ("LDA", "long", FLY), ("CMP", "imm", FLY_VALUE), ("BNE", "out"),
         ("LDA", "dp", 0x58), ("CMP", "imm", 0x01), ("BNE", "out"),
         ("LDA", "long", st.ATTRACT_DEMO_ON), ("CMP", "imm", DEMO_ON_VALUE), ("BEQ", "out"),  # (also $58 = 1)
         ("LDA", "abs", 0x0F51), ("AND", "imm", 0x03), ("TAX",),            # where: by the car
         ("LDA", "imm", 0x80), ("STA", "abs", 0x2115),
         ("LDA", "longx", "vlo"), ("STA", "abs", 0x2116),
         ("LDA", "longx", "vhi"), ("STA", "abs", 0x2117),
         ("LDA", "long", SEDAN), ("CMP", "imm", SEDAN_VALUE), ("BNE", "notsedan"),
         ("LDX", "imm", 0x04),                                               # what: the sedan's
         "notsedan:",
         ("LDA", "long", BIKE), ("CMP", "imm", BIKE_VALUE), ("BNE", "notbike"),
         ("LDX", "imm", 0x05),                                               # or the bike's
         "notbike:",
         ("LDA", "long", BIEBAR), ("CMP", "imm", BIEBAR_VALUE), ("BNE", "notbiebar"),
         ("LDX", "imm", 0x06),                                               # or Bie-Bar's
         "notbiebar:",
         ("LDA", "long", DINITIAL), ("CMP", "imm", DINITIAL_VALUE), ("BNE", "notdini"),
         ("LDX", "imm", 0x07),                                               # or Dinitial's
         "notdini:",
         ("LDA", "longx", "slo"), ("STA", "abs", 0x4302),
         ("LDA", "longx", "shi"), ("STA", "abs", 0x4303),
         ("LDA", "imm", CODE_BANK), ("STA", "abs", 0x4304),
         ("LDA", "imm", 0x01), ("STA", "abs", 0x4300), ("LDA", "imm", 0x18), ("STA", "abs", 0x4301),
         ("LDA", "imm", TILE_BYTES), ("STA", "abs", 0x4305), ("STZ", "abs", 0x4306),
         ("LDA", "imm", 0x01), ("STA", "abs", 0x420B),
         ("PLP",), ("JML", "long", next_nmi)]
    vram = [VRAM + 16 * 3 * c for c in range(4)]
    a += ["vlo:", ("db", bytes(v & 0xFF for v in vram)), "vhi:", ("db", bytes(v >> 8 for v in vram))]
    # the tiles follow the code; their addresses need the code's length: assemble twice
    code, labels = assemble(a + ["slo:", ("db", bytes(len(CARS))), "shi:", ("db", bytes(len(CARS))), "tiles:"],
                            CODE_ADDR, CODE_BANK)
    t0 = labels["tiles"]
    src = [t0 + TILE_BYTES * k for k in range(len(CARS))]
    a += ["slo:", ("db", bytes(s & 0xFF for s in src)), "shi:", ("db", bytes(s >> 8 for s in src)),
          "tiles:", ("db", b"".join(tiles(c) for c in CARS))]
    code, labels = assemble(a, CODE_ADDR, CODE_BANK)
    assert labels["tiles"] == t0
    return code, labels


def apply(rom, log=print):
    soff = lorom(0x00, sv.NMI_STUB)
    assert bytes(rom[soff:soff + 4]) == bytes([0x20, 0x70, 0x84, 0x22])
    next_nmi = int.from_bytes(rom[soff + 4:soff + 7], "little")
    code, labels = program(next_nmi)
    base = lorom(CODE_BANK, CODE_ADDR)
    assert all(b == 0xFF for b in rom[base:base + len(code)]), "bank $13 isn't free there"
    rom[base:base + len(code)] = code
    rom[soff + 4:soff + 7] = (CODE_BANK << 16 | labels["nmi"]).to_bytes(3, "little")
    log(f"flyover: the Master ending flies the driven taxi (or the sedan) seen from above; "
        f"{len(code)} bytes at ${CODE_BANK:02X}:{CODE_ADDR:04X}")


def preview(path=None, scale=8):
    path = path or os.path.join(ROOT, "out", "flyover_views.png")
    for c in ("sedan", "bike", "biebar", "dinitial"):
        _register(c)
    pad = 4
    sheet = np.full((H + 2 * pad, len(CARS) * (16 + 2 * pad), 3), (214, 214, 196), np.uint8)
    for i, car in enumerate(CARS):
        old = g.CAR
        g.use_car(car)
        pal = g.palette()
        g.use_car(old)
        q = sprite(car)
        x0 = pad + i * (16 + 2 * pad)
        for y in range(H):
            for x in range(16):
                if q[y, x]:
                    sheet[pad + y, x0 + x] = pal[q[y, x]]
    Image.fromarray(sheet).resize((sheet.shape[1] * scale, sheet.shape[0] * scale),
                                  Image.NEAREST).save(path)
    return path


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "preview"
    print(render() if cmd == "render" else preview())
