"""The taxi drawn over the Blue Falcon's sprites: Crazy Taxi's Cadillac (Axel's cab), from a
101-frame turntable rendered from the game's model (cadillac_turntable.png, made by
tools/ct_models.py; SOURCE = "gif" goes back to the earlier taxianimation.gif).

What the Blue Falcon looks like in F-Zero, and where it lives (all found by watching VRAM, OAM
and DMA in Mesen, see README):

* In a race the player's car is 3 columns x 2 rows of 16x16 sprites (48x32), sprite
  palette 4. Its tiles are uploaded once per race: $08:F000-$FBFF to VRAM tiles 160-255,
  plus 2-tile pieces from $08:FC00-$FFFF, $09:FC00-$FEFF and $0B:FC00/$FE00 (spare space in
  the other cars' banks). The pose table at ROM $17C70 (3 columns of top/bottom tile bytes,
  bit 0 = mirrored) picks the tiles per pose:
    straight      160/192  206/174  160/192 mirrored
    lean 1-3      162/194  224/174  168/200   (and 164..170, 166..172; the centre top and the
                  sides change separately as the car eases into a turn)
    hard turn     230/236  232/238  234/14    (D-pad held), + an 8x8 tile 261 at (24,14)
    drift         12/44    232/238  76/108    (L or R held); 140 is its centre top variant
    (unseen)      46/142   78/..    110/..    (spin or crash; filled from a harder turn)
  Turning right is the same poses mirrored by the hardware, so only the left-hand views are
  drawn (the turntable's frame 37 is straight from behind; frames 38-62 turn the nose left,
  to the side view with the nose on the left; 36 down to 12 turn it right).
* Colour 7 of palette 4 is cycled by the game (dark to bright red: the Blue Falcon's four
  engine glows). The taxi uses it for its tail lights.
* The lives icon in the race HUD: one 16x16 sprite, $08:EAA0 (tiles 456/457) and $08:EAE0
  (472/473).
* The car-select screen spins the car all the way round with the rivals' near views (0-12,
  the other half flipped): $08:8000 (the rear, a mirrored 24x32 half) and $08:8180 + 0x300*k
  (48x32: a row of 12 tiles for the top 16 pixels, then a row of 12 for the bottom). The
  taxis' spin now has views of its own, at one scale (SPIN_VIEWS).
* Palette 4 is at ROM $7CD80 (one copy, used by both screens).
"""
import os

import numpy as np
from PIL import Image, ImageSequence

import ct_models
import sound_test as st

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SOURCE = "turntable"            # or "gif"
GIF = os.path.join(ROOT, "taxianimation.gif")
SHADOW = (141, 141, 141)        # the GIF's shadow colour (dropped)
REAR = 37                       # the straight-from-behind frame (both sources)
# The same with the driver on the centre line (the turntable's extra frames), for the views
# the game stores as a mirrored half; the GIF has no driver.
REAR_CENTRED = 101 if SOURCE == "turntable" else REAR
FRONT_CENTRED = 102 if SOURCE == "turntable" else 87
# The race poses' frames without the driver, and with him flat in ct_models.DRIVER_MARKER
# (turntable frames 103-116); the GIF has no driver.
NO_DRIVER = ({f: 103 + k for k, f in enumerate(ct_models.TT_NO_DRIVER)}
             if SOURCE == "turntable" else {})
DRIVER_ONLY = ({f: 103 + len(ct_models.TT_NO_DRIVER) + k
                for k, f in enumerate(ct_models.TT_DRIVER_ONLY)} if SOURCE == "turntable" else {})


def no_driver(f):
    return frames()[NO_DRIVER[f]] if f in NO_DRIVER else None

PALETTE_ROM = 0x7CD80            # + 0x20 per car: sprite palettes 4-7
TAIL = 7                        # palette entry the game cycles through reds (in every car's)


def lorom(bank, addr):
    return (bank & 0x7F) * 0x8000 + (addr - 0x8000)


# ------------------------------------------------------------------ the four cars

# F-Zero keeps its four cars by an index ($52) that picks everything of theirs: sprite bank
# $08 + c (race tiles, rival and car-select views, list icons, lives icon), sprite palette
# 4 + c (ROM $7CD80 + 0x20c; the menu's copy at $76180 + 0x20c), the jump view at
# $0E:E200 + 0x180c. The car-select list shows them as Blue Falcon, Golden Fox, Wild Goose,
# Fire Stingray (c = 0, 2, 1, 3). Each becomes one of Crazy Taxi's taxis, its driver at the
# wheel, in the game's driver order down the list.
FZ_CARS = {0: "cadillac", 2: "impala", 1: "mustang", 3: "mercury"}
FZ_NAMES = {0: "Blue Falcon", 2: "Golden Fox", 1: "Wild Goose", 3: "Fire Stingray"}
CAR = 0                         # the car being drawn (set by use_car)
# Cars beyond the four (sedan.py's unlockable sedan): name -> dict of where its pieces go and
# how it's coloured: bank (its race tiles and views, laid out like bank $08), drift, jump,
# race_pal, menu_pal (file offsets), view_banks (normal, flipped), palette (16 entries),
# quantize (RGBA -> indices), driver (False: no driver sprite).
EXTRA_CARS = {}


def use_car(c):
    global CAR
    CAR = c


def car_bank():
    if CAR in EXTRA_CARS:
        return EXTRA_CARS[CAR]["bank"]
    return 0x08 + CAR


# ------------------------------------------------------------------ the source frames

_frames = {}


def frames():
    if CAR not in _frames and SOURCE == "turntable":
        _frames[CAR] = ct_models.turntable_frames(ct_models.turntable_path(FZ_CARS.get(CAR, CAR)))
    if CAR not in _frames:
        out = []
        for f in ImageSequence.Iterator(Image.open(GIF)):
            a = np.array(f.convert("RGBA"))
            shadow = (a[..., 0] == SHADOW[0]) & (a[..., 1] == SHADOW[1]) & (a[..., 2] == SHADOW[2])
            a[shadow, 3] = 0
            out.append(a)
        _frames[CAR] = out
    return _frames[CAR]


def bbox(a):
    ys, xs = np.nonzero(a[..., 3] > 0)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def shrink(a, w, h, box=None):
    """Box-filter an RGBA frame (cropped to the car, or to box) to w x h; alpha by coverage."""
    x0, y0, x1, y1 = box or bbox(a)
    crop = a[y0:y1, x0:x1].astype(np.float64)
    alpha = crop[..., 3:4] / 255
    pre = np.concatenate([crop[..., :3] * alpha, alpha], axis=2)
    chans = []
    for c in range(4):
        ch = Image.fromarray(pre[..., c].astype(np.float32))
        chans.append(np.array(ch.resize((w, h), Image.BOX)))
    al = chans[3]
    rgb = np.stack(chans[:3], axis=2) / np.maximum(al[..., None], 1e-6)
    out = np.zeros((h, w, 4), np.float64)
    out[..., :3] = np.clip(rgb, 0, 255)
    out[..., 3] = al
    return out


def view(frame, w, h, box=(48, 32), bottom=True):
    """A GIF frame at w x h (alpha 0..1), centred on a box-sized canvas, sitting on its floor."""
    small = shrink(frames()[frame], w, h)
    W, H = box
    out = np.zeros((H, W, 4))
    x = (W - w) // 2
    y = H - h if bottom else (H - h) // 2
    out[y:y + h, x:x + w] = small
    return out


def symmetric(img):
    """Mirror the left half over the right (the straight pose's sides are one mirrored tile)."""
    out = img.copy()
    W = img.shape[1]
    out[:, W - W // 2:] = img[:, :W // 2][:, ::-1]
    return out


# ------------------------------------------------------------------ the poses

SX, SY = None, None


def scale():
    """One scale for every pose: the straight-behind taxi 44 px wide, 31 tall (a little
    squashed vertically; the GIF's camera was higher than F-Zero's and needed more)."""
    x0, y0, x1, y1 = bbox(frames()[REAR])
    return 44 / (x1 - x0), 31 / (y1 - y0)


def pose_image(frame, max_w=48, box=(48, 32), src=None):
    """A pose's picture: `frame` sized and placed as the poses are; src: another RGBA array
    to draw in its place (cropped the same way), such as the frame without the driver."""
    return placed(frames()[frame] if src is None else src, bbox(frames()[frame]), max_w, box)


def placed(a, bb, max_w=48, box=(48, 32)):
    sx, sy = scale()
    x0, y0, x1, y1 = bb
    w = min(max_w, round((x1 - x0) * sx))
    h = min(box[1], round((y1 - y0) * sy))
    W, H = box
    out = np.zeros((H, W, 4))
    out[H - h:, (W - w) // 2:(W - w) // 2 + w] = shrink(a, w, h, bb)
    return out


# Poses: name -> (frame, [(x, y, tile, mirrored, size)]); size 16 = a 16x16 sprite.
# The game's straight pose mirrors its left column for its right, so the pose table's
# straight entries (POSE_STRAIGHT) point at the first lean step's tiles instead, which have
# their own right column, and those are drawn from the straight-behind frame: the car leans
# in two steps now, not three (the first was 3.6 degrees). The straight pose's own tiles
# (160, 192, 206) are free, and hold the driver sprite (see DRIVER_LOOKS). The poses are drawn
# without the driver (NO_DRIVER).
POSES = {
    "hard": (41, [(0, 0, 230, 0, 16), (0, 16, 236, 0, 16), (16, 0, 232, 0, 16), (16, 16, 238, 0, 16),
                  (32, 0, 234, 0, 16), (32, 16, 14, 0, 16)]),
    "drift": (41, [(0, 0, 12, 0, 16), (0, 16, 44, 0, 16), (32, 0, 76, 0, 16), (32, 16, 108, 0, 16),
                   (16, 0, 140, 0, 16)]),
    "lean1": (REAR if SOURCE == "turntable" else 38, [(0, 0, 162, 0, 16), (0, 16, 194, 0, 16), (16, 0, 224, 0, 16),
                   (16, 16, 174, 0, 16), (32, 0, 168, 0, 16), (32, 16, 200, 0, 16)]),
    "lean2": (39, [(0, 0, 164, 0, 16), (0, 16, 196, 0, 16), (16, 0, 226, 0, 16), (32, 0, 170, 0, 16),
                   (32, 16, 202, 0, 16)]),
    "lean3": (40, [(0, 0, 166, 0, 16), (0, 16, 198, 0, 16), (16, 0, 228, 0, 16), (32, 0, 172, 0, 16),
                   (32, 16, 204, 0, 16)]),
    "slide": (45, [(0, 0, 46, 0, 16), (0, 16, 142, 0, 16), (16, 0, 78, 0, 16), (16, 16, 256, 0, 16),
                   (32, 0, 110, 0, 16), (32, 16, 258, 0, 16), (48, 18, 260, 0, 8)]),
}
# The slide (braking or banking hard into a turn) is wider: an 8x8 piece at (48, 18) sticks
# out past the 48-pixel body. Its image is 56 wide, and what falls outside the sprites is cut.
WIDE = {"slide": 56}
# Tile 261 (8x8) is laid over the body at (24, 14) in both the hard turn and the slide; the
# body under it is drawn already, so it stays empty rather than disagree with one of them.
# Tiles shared between poses are drawn by the first pose listed above that uses them (the
# first lean step's centre bottom, 174, is every lean's too; the hard turn's centre column is
# the drift's). Each pose's own image is drawn whole, so where a shared tile comes from
# another view the seam is a pixel or two off.


# ------------------------------------------------------------------ the palette

def rgb15(c):
    r, g, b = (min(31, round(v / 255 * 31)) for v in c)
    return r | g << 5 | b << 10


def rgb24(v):
    return tuple(round(((v >> s) & 31) * 255 / 31) for s in (0, 5, 10))


# Palette 4, entry by entry against the Blue Falcon's, so that the Blue Falcon frames left as
# they were (the small, far-away rival views) come out as a yellow car: its blues become the
# taxi's yellows and oranges, its green canopy the windscreen, its pink stripe the seats.
#        Blue Falcon            taxi
PALETTE = [
    None,                       # 0 transparent (kept)
    (44, 36, 36),               # 1 black          -> near-black brown (outlines, tyres)
    (255, 255, 255),            # 2 white          -> white (checks, rings)
    (255, 232, 140),            # 3 light blue     -> pale yellow (highlights)
    (244, 204, 64),             # 4 sky blue       -> taxi yellow
    (222, 156, 60),             # 5 blue           -> orange
    (150, 92, 58),              # 6 dark blue      -> dark orange-brown
    (200, 0, 0),                # 7 engine glow    -> tail lights (the game cycles this one)
    (205, 225, 235),            # 8 white          -> chrome
    (52, 176, 64),              # 9 cyan           -> green (Axel's hair)
    (186, 36, 40),              # 10 pink          -> red (seats)
    (148, 168, 214),            # 11 light grey    -> light blue-grey (bumper)
    (100, 128, 164),            # 12 grey          -> blue-grey
    (78, 88, 114),              # 13 dark grey     -> dark blue-grey
    (60, 104, 196),             # 14 green         -> windscreen blue
    (110, 30, 36),              # 15 yellow        -> dark red (the seats' shadows)
]
# The other taxis' palettes are fitted to their own pictures (fit_palette): 14 colours by
# k-means in Lab over the race poses, the views and (weighted up) the driver, then laid on the
# car's original entries darkest to darkest, so the far-away views left as the F-Zero car
# keep their light and shade. Entry 7 is the tail lights in every car (the game cycles it).
_palettes = {0: PALETTE}
ORIGINAL_PALETTES = {}          # car -> its F-Zero palette (from the ROM, set by apply)


def palette():
    if CAR in EXTRA_CARS:
        return EXTRA_CARS[CAR]["palette"]
    if CAR not in _palettes:
        _palettes[CAR] = fit_palette()
    return _palettes[CAR]


def snes_pal():
    return [None] + [rgb24(rgb15(c)) for c in palette()[1:]]


_pal_labs = {}


def _pal_lab():
    if CAR not in _pal_labs:
        _pal_labs[CAR] = _lab(np.array(snes_pal()[1:], np.float64))
    return _pal_labs[CAR]


SNES_PAL = [None] + [rgb24(rgb15(c)) for c in PALETTE[1:]]


def _lab(rgb):
    """CIE Lab for nearest-colour matching (sRGB, D65)."""
    c = np.asarray(rgb, np.float64) / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def fit_palette(k=14, seed=1):
    """A 16-entry palette for the current car (see _palettes)."""
    samples, weights = [], []

    def take(img, w=1.0, mask=None):
        a = img.reshape(-1, 4)
        keep = a[:, 3] >= 0.5
        if mask is not None:
            keep &= mask.reshape(-1)
        rgb = a[keep, :3]
        tail = tail_mask(rgb[:, 0], rgb[:, 1], rgb[:, 2])
        samples.append(rgb[~tail])
        weights.append(np.full((~tail).sum(), w))

    for f in (37, 39, 40, 41, 45):
        take(pose_image(f, src=no_driver(f)))
    for ang in (22.5, 45, 90, 135, 180):
        take(view(_view_frame(ang), 44, 30))
    for f, pose in ((37, "lean1"), (41, "hard"), (33, "hard")):
        pic, cov = driver_layer(f, pose)
        take(pic, 6.0, cov >= 0.5)
    X = _lab(np.concatenate(samples))
    W = np.concatenate(weights)
    rng = np.random.default_rng(seed)
    cent = [X[rng.integers(len(X))]]
    for _ in range(k - 1):                          # k-means++ seeding
        d = np.min([((X - c) ** 2).sum(1) for c in cent], axis=0) * W
        cent.append(X[rng.choice(len(X), p=d / d.sum())])
    cent = np.array(cent)
    for _ in range(30):
        lab_d = ((X[:, None] - cent[None]) ** 2).sum(-1)
        lab_i = lab_d.argmin(1)
        for j in range(k):
            m = lab_i == j
            if m.any():
                cent[j] = (X[m] * W[m, None]).sum(0) / W[m].sum()
    rgbs = []
    for j in range(k):
        m = lab_i == j
        rgb = np.concatenate(samples)[m]
        rgbs.append(tuple(int(v) for v in np.clip((rgb * W[m, None]).sum(0) / W[m].sum(), 0, 255)))
    # darkest to darkest against the original entries 1-6 and 8-15
    orig = ORIGINAL_PALETTES.get(CAR)
    slots = [i for i in range(1, 16) if i != TAIL]
    out = [None] * 16
    out[TAIL] = (200, 0, 0)
    mine = sorted(rgbs, key=lambda c: _lab(np.array(c, float))[0])
    if orig:
        slots = sorted(slots, key=lambda i: _lab(np.array(orig[i], float))[0])
    for i, c in zip(slots, mine):
        out[i] = c
    return out


def tail_mask(r, g, b):
    """The turntable's tail-light lenses: their marker colour (magenta; an extra car may have
    its own, EXTRA_CARS' "tail" test)."""
    if CAR in EXTRA_CARS and "tail" in EXTRA_CARS[CAR]:
        return EXTRA_CARS[CAR]["tail"](r, g, b)
    return np.minimum(r, b) - g > 40


def quantize(img, tail_from=0.55):
    """RGBA (alpha 0..1) -> palette indices, 0 where mostly transparent. The tail lights become
    entry 7: in the turntable, its lenses' marker colour (magenta); in the GIF, strong reds in
    the lower part of the car (other reds become the seats' colour)."""
    if CAR in EXTRA_CARS:
        return EXTRA_CARS[CAR]["quantize"](img)
    h, w = img.shape[:2]
    lab = _lab(img[..., :3])
    d = ((lab[..., None, :] - _pal_lab()[None, None]) ** 2).sum(-1)
    d[..., TAIL - 1] = np.inf
    idx = d.argmin(-1) + 1
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    if SOURCE == "turntable":
        tail = tail_mask(r, g, b)
    else:
        red = (r > 140) & (r > g * 1.8) & (r > b * 1.8)
        tail = red & (np.arange(h)[:, None] >= tail_from * h)
    idx = np.where(tail, TAIL, idx)
    return np.where(img[..., 3] >= 0.5, idx, 0).astype(np.uint8)


# ------------------------------------------------------------------ tiles

def enc4(t):
    b = bytearray(32)
    for y in range(8):
        for x in range(8):
            v, s = int(t[y, x]), 7 - x
            b[y * 2] |= (v & 1) << s
            b[y * 2 + 1] |= ((v >> 1) & 1) << s
            b[16 + y * 2] |= ((v >> 2) & 1) << s
            b[16 + y * 2 + 1] |= ((v >> 3) & 1) << s
    return bytes(b)


def tiles_of(img):
    """An index image (multiple of 8 each way) -> rows of 8x8 tiles."""
    h, w = img.shape
    return [[img[y:y + 8, x:x + 8] for x in range(0, w, 8)] for y in range(0, h, 8)]


# ------------------------------------------------------------------ the player's car

# Where each VRAM tile of the race-time car comes from: (ROM offset of the upload, first tile,
# tiles). Found by logging the race's DMA to VRAM ($00:D20A): the car's bank, $F000 (the main
# block) and $FC00-$FFFF (2-tile pieces, in the order of the table at $02:FF8C). The drift's
# tiles (12/44/76/108 and the rows under them) came from $09:FC00 for the Blue Falcon and
# $09:FD00 for the Golden Fox, which are the Wild Goose's own pieces, and the other two cars
# had none; with four different taxis that can't be shared, so the loader there is replaced
# (DRIFT_LOADER) and every car's come from its own 0x200 bytes at DRIFT_TILES.
DRIFT_TILES = 0x138000                      # + 0x200 per car
DRIFT_VRAM = [12, 28, 44, 60, 76, 92, 108, 124]     # 2 tiles each, in this order


# The car bank's pieces besides the main block ($F000 -> tiles 160-255): (address, first tile,
# tiles). The turn poses use them (attract_demo.py uploads them for the demo's car too).
PIECES = [(0xFC00, 14, 2), (0xFC40, 46, 2), (0xFC80, 78, 2), (0xFCC0, 110, 2), (0xFD00, 142, 2),
          (0xFE00, 30, 2), (0xFE40, 62, 2), (0xFE80, 94, 2), (0xFEC0, 126, 2), (0xFF00, 158, 2),
          (0xFD40, 256, 6), (0xFF40, 272, 6)]


def player_uploads():
    b = car_bank()
    out = [(lorom(b, 0xF000), 160, 96)]
    out += [(lorom(b, src), tile, n) for src, tile, n in PIECES]
    d = (EXTRA_CARS[CAR]["drift"] if CAR in EXTRA_CARS
         else lorom(DRIFT_TILES >> 16, DRIFT_TILES & 0xFFFF) + 0x200 * CAR)
    out += [(d + 0x40 * i, tile, 2) for i, tile in enumerate(DRIFT_VRAM)]
    return out


def player_images():
    out = {}
    for name, (frame, sprites) in POSES.items():
        wide = WIDE.get(name, 48)
        if wide > 48:
            # 50 wide from the left edge: only the last two columns rely on the small piece
            img = pose_image(frame, max_w=50, box=(50, 32), src=no_driver(frame))
            img = covered(np.pad(img, ((0, 0), (0, wide - 50), (0, 0))), sprites)
        else:
            img = pose_image(frame, src=no_driver(frame))
        out[name] = quantize(img)
    return out


def covered(img, sprites):
    """Keep only what the pose's sprites cover (the rest of a wide image never shows)."""
    mask = np.zeros(img.shape[:2], bool)
    for x, y, _, _, size in sprites:
        mask[y:y + size, x:x + size] = True
    out = img.copy()
    out[~mask, 3] = 0
    return out


def player_tiles():
    """VRAM tile -> 8x8 indices for every tile the poses (and the driver sprite) use."""
    imgs = player_images()
    vram = driver_tiles() if SOURCE == "turntable" and EXTRA_CARS.get(CAR, {}).get("driver", True) else {}
    for name, (_, sprites) in POSES.items():
        img = imgs[name]
        for x, y, tile, mirrored, size in sprites:
            block = img[y:y + size, x:x + size]
            if mirrored:
                block = block[:, ::-1]
            parts = [(tile, block)] if size == 8 else [
                (tile, block[:8, :8]), (tile + 1, block[:8, 8:]),
                (tile + 16, block[8:, :8]), (tile + 17, block[8:, 8:])]
            for t, b in parts:
                vram.setdefault(t, b.copy())
    return vram, imgs


def write_player(rom):
    vram, imgs = player_tiles()
    blank = np.zeros((8, 8), np.uint8)
    for off, first, n in player_uploads():
        for k in range(n):
            rom[off + 32 * k:off + 32 * k + 32] = enc4(vram.get(first + k, blank))
    return imgs


# The drift entry of the pose table is picked per car ($00:D7F5: $02:FC4C + c, an offset from
# $02:FC70): the Blue Falcon's ($40: 12/44, 232/238, 76/108) for all four now.
DRIFT_ENTRY = 0x17C4C
DRIFT_LOADER_AT = 0xD265                    # LDA $52 ... (the drift tiles' uploads) -> JSL; BRA
DRIFT_LOADER = 0x138B00


def drift_loader_code():
    """Uploads the car's drift tiles (DMA channel 0, set up by the caller, $00:D20A)."""
    a = DRIFT_TILES & 0xFFFF
    vram = DRIFT_LOADER + 0x40
    return _assemble([
        "08", "c220", "e210",               # PHP; REP #$20; SEP #$10
        "af520000",                         # LDA $000052
        "290300", "eb", "0a",               # AND #3; XBA; ASL      (c * 0x200)
        "18", f"69{a & 0xFF:02x}{a >> 8:02x}", "8d0243",   # CLC; ADC #lo; STA $4302
        "e220", f"a9{DRIFT_TILES >> 16:02x}", "8d0443",    # SEP #$20; LDA #bank; STA $4304
        "c220", "a200",                     # REP #$20; LDX #0
        ":loop",
        f"bf{vram & 0xFF:02x}{(vram >> 8) & 0xFF:02x}{vram >> 16:02x}",   # LDA vram,X
        "8d1621", "a94000", "8d0543",       # STA $2116; LDA #$40; STA $4305
        "e220", "a901", "8d0b42", "c220",   # SEP #$20; LDA #1; STA $420B; REP #$20
        "e8", "e8", "e010", ("d0", ":loop"),  # INX; INX; CPX #16; BNE loop
        "28", "6b",                         # PLP; RTL
    ])


# The race-start setup ($00:D71D) builds the player's pose table and sprite counts by car:
# odd cars (the Wild Goose and Fire Stingray, $52 & 1 -> $22) take an alternate table with
# their own tile arrangement and sprite counts, and only the Blue Falcon and Golden Fox get
# the 8x8 pieces of the hard turn and slide ($FD0A / $FD2A by $52 & 2). The taxis all share
# the Blue Falcon's layout, so these read car 0 instead of $52 (the palette bits at $D72B
# still come from $52).
SAME_SETUP = [(0xD732, "a5522901", "a900eaea"),     # LDA $52; AND #1 -> LDA #0; NOP; NOP ($22)
              (0xD782, "a652", "a200"),             # LDX $52 -> LDX #0 (counts at $FC1A/$FC24)
              (0xD826, "a552", "a900")]             # LDA $52 -> LDA #0 (the 8x8 pieces)


def write_same_setup(rom):
    for a, old, new in SAME_SETUP:
        i = a - 0x8000
        assert rom[i:i + len(old) // 2] == bytes.fromhex(old), (hex(a), rom[i:i + 4].hex())
        rom[i:i + len(new) // 2] = bytes.fromhex(new)


def write_drift_loader(rom):
    i = DRIFT_ENTRY
    assert rom[i:i + 4] == bytes.fromhex("404c584c"), rom[i:i + 4].hex()
    rom[i:i + 4] = b"\x40" * 4
    code = drift_loader_code()
    c = _rom_addr(DRIFT_LOADER)
    assert len(code) <= 0x40 and set(rom[c:c + 0x50]) == {0xFF}
    rom[c:c + len(code)] = code
    rom[c + 0x40:c + 0x50] = b"".join((0x4000 + 16 * t).to_bytes(2, "little") for t in DRIFT_VRAM)
    i = DRIFT_LOADER_AT - 0x8000
    assert rom[i:i + 6] == bytes.fromhex("a5528901d062"), rom[i:i + 6].hex()
    a = DRIFT_LOADER
    # JSL loader; BRA $D2CD (the routine's PLP; RTS)
    rom[i:i + 6] = bytes([0x22, a & 0xFF, (a >> 8) & 0xFF, a >> 16, 0x80, 0xD2CD - (DRIFT_LOADER_AT + 6)])


# ------------------------------------------------------------------ the rivals' views and car select

# The 58 views of a car (by bank: $08 is the Blue Falcon's) as the game streams them for a
# rival and for the car-select screen: offsets at ROM $17DCB, bytes per DMA row (/2) at
# $17EB3. Groups 1 and 2 are 48x32 (two sets, the second seen from lower down), 13 views
# each from straight behind to straight ahead with the nose turning left, 11.25 degrees apart
# to the side view, then 22.5; the two ends are one mirrored 24x32 half. The smaller groups
# follow (SMALL_VIEWS).
ANGLES = [0, 11.25, 22.5, 33.75, 45, 56.25, 67.5, 78.75, 90, 112.5, 135, 157.5, 180]
TABLE_OFFS, TABLE_SIZES = 0x17DCB, 0x17EB3


def gif_frame(angle):
    """The frame showing the taxi turned `angle` degrees nose-left from straight behind (the
    nose turns left as the frame number goes up from 37)."""
    return round(REAR + angle * 101 / 360) % 101


def _view_frame(angle, right=False, full_ends=False):
    """The frame for a rival view; the two that are stored as a mirrored half have the driver
    centred (unless full_ends: drawn whole, see VIEW_BANK). right: the nose turned right
    instead (the frames below REAR)."""
    if angle in (0, 180):
        if not full_ends:
            return {0: REAR_CENTRED, 180: FRONT_CENTRED}[angle]
        return gif_frame(angle)
    return gif_frame(-angle) if right else gif_frame(angle)


def rival_image(angle, flat=1.0, box=(48, 32), min_h=22, right=False, full_ends=False):
    """rival_rgba, in the car's palette."""
    return quantize(rival_rgba(angle, flat, box, min_h, right, full_ends))


def rival_rgba(angle, flat=1.0, box=(48, 32), min_h=22, right=False, full_ends=False):
    """The taxi at an angle, fitted to the box (each view fills it, as the game's cars do; side
    views are stretched up to min_h tall so they don't thin to a sliver). right: the taxi
    turned right by the angle, stored mirrored (see MIRROR_BANK). full_ends: dead behind and
    dead ahead drawn whole, with the driver in his seat, not as a mirrored half."""
    half = angle in (0, 180) and not full_ends
    f = _view_frame(angle, right, full_ends)
    a = frames()[f]
    x0, y0, x1, y1 = bbox(a)
    sx, sy = scale()
    w, h = x1 - x0, (y1 - y0) * sy / sx * flat        # squashed like the player view
    s = min(box[0] / w, box[1] / h)
    W, H = round(w * s), round(h * s)
    if H < min_h:
        H = min(box[1], min_h, round(H * 1.7))
    W = min(W, box[0] - 4 if half else box[0])
    img = view(f, W, H, box)
    if half:
        img = symmetric(img)
    elif right:
        img = img[:, ::-1]
    return img


# The car-select spin (views 0-12: straight behind round to straight ahead, the other half
# flipped; it goes all the way round) at one scale for all thirteen, so the car keeps its
# size as it turns: the rivals' views each fill the
# box, which drew it from behind at twice its size from the side (a long car in a 48x32 box).
# The scale is the largest at which the longest view fits; every view is stretched up by
# SPIN_STRETCH, about as the side views were. Half the spin is drawn flipped, from the
# pre-mirrored set (as the race's, FLIP_BANK), so both sets are redrawn. The taxis' spin views
# are in banks of their own (MENU_BANK + car and MENU_FLIP_BANK + car: copies of the car's two
# view banks with views 0-12 redrawn), which sedan.py's view-bank routine picks on the menus
# ($54 = 1); an extra car's are its menu_banks (EXTRA_CARS), its view_banks being the race's
# (the player's own machine, drawn by the rival routine after the finish).
SPIN_VIEWS = 13
SPIN_STRETCH = 1.3
MENU_BANK = 0x2E                            # banks $2E-$31
MENU_FLIP_BANK = 0x32                       # banks $32-$35


_spin_boxes = {}


def spin_box():
    """The turntable area every spin view is cut from: the union of the car's boxes over the
    spin's angles, both ways round. One crop and one scale for all of them, so the car turns
    in place (the turntable's axis stays put) rather than each view sitting on its own lowest
    pixel (the near bumper from behind, the wheels from the side), which bobbed it."""
    if CAR not in _spin_boxes:
        bbs = [bbox(frames()[_view_frame(a, r, full_ends=True)])
               for a in ANGLES[:SPIN_VIEWS] for r in (False, True)]
        _spin_boxes[CAR] = (min(b[0] for b in bbs), min(b[1] for b in bbs),
                            max(b[2] for b in bbs), max(b[3] for b in bbs))
    return _spin_boxes[CAR]


def spin_rgba(angle, right=False, box=(48, 32)):
    """The taxi turned `angle` degrees nose-left for the car-select spin: spin_box scaled to fit
    the box (stretched up by SPIN_STRETCH), centred, on the box's floor. right: turned right
    instead, stored mirrored (as rival_rgba's)."""
    sx, sy = scale()
    x0, y0, x1, y1 = spin_box()
    w, h = x1 - x0, (y1 - y0) * sy / sx * SPIN_STRETCH
    s = min(box[0] / w, box[1] / h)
    W, H = min(box[0], round(w * s)), min(box[1], round(h * s))
    small = shrink(frames()[_view_frame(angle, right, full_ends=True)], W, H, box=(x0, y0, x1, y1))
    img = np.zeros((box[1], box[0], 4))
    x = (box[0] - W) // 2
    img[box[1] - H:, x:x + W] = small
    return img[:, ::-1] if right else img


def view_table(rom):
    """-> (offsets, bytes per DMA row) of views 0-57, as the ROM has them now."""
    return ([rom[TABLE_OFFS + 2 * i] | rom[TABLE_OFFS + 2 * i + 1] << 8 for i in range(58)],
            [rom[TABLE_SIZES + i] * 2 for i in range(58)])


def write_rivals(rom, bank=None, right=False, table=None, full_ends=False, spin=False):
    """spin: views 0-12 are the car-select spin's (spin_rgba), not the rivals'."""
    bank = bank or car_bank()
    offs, sizes = table or view_table(rom)
    imgs = []
    for i in range(26):
        group, k = divmod(i, 13)
        if spin and i < SPIN_VIEWS:
            img = quantize(spin_rgba(ANGLES[k], right))
        else:
            img = rival_image(ANGLES[k], flat=0.85 if group else 1.0, right=right, full_ends=full_ends)
        imgs.append(img)
        n = sizes[i] // 32                                  # tiles per DMA row
        off = lorom(bank, offs[i])
        if ANGLES[k] in (0, 180) and not full_ends:
            img = img[:, :24]                               # the stored left half
        rows = tiles_of(img)                                # 4 rows of tiles
        a = rows[0] + rows[2]                               # DMA row A: tile rows 0 and 2
        b = rows[1] + rows[3]                               # DMA row B: tile rows 1 and 3
        assert len(a) == n, (i, n, len(a))
        for j, t in enumerate(a):
            rom[off + 32 * j:off + 32 * j + 32] = enc4(t)
        for j, t in enumerate(b):
            rom[off + sizes[i] + 32 * j:off + sizes[i] + 32 * j + 32] = enc4(t)
    return imgs


# The far views (26-56): the farther a rival, the fewer angles and the smaller the picture.
# Each is drawn by a sprite layout in bank 0 (the rival code picks it by distance class and by
# whether the view is a side or an end one, separately from the view itself): 2 bytes of
# size bits (2 a sprite: bit 1 = 16x16), then (dx as 16 bits, dy, tile, attributes) per
# sprite until $80 $00; tiles count from the view's VRAM base, DMA row A at 0, row B at 16.
# Some layouts overlap 16x16 sprites (40 px from three) or mirror one half for the other.
# A view's tiles are cut from a taxi picture of the layout's size at their first placement.
# The angles (nose turning left from straight behind) are read off the Blue Falcon's views.
SMALL_VIEWS = [                 # (distance class, first view, angles)
    (2, 26, ANGLES),
    (3, 39, [0, 33.75, 67.5, 90, 112.5, 135, 180]),
    (4, 46, [0, 45, 90, 135, 180]),
    (5, 51, [0, 90, 180]),
    (6, 54, [0]), (7, 55, [0]), (8, 56, [0])]
SMALL_LAYOUTS = {               # class -> (side layout, end layout), in bank 0
    2: (0xFBAB, 0xFCE4), 3: (0xFC03, 0xFCE4), 4: (0xFC47, 0xFD06), 5: (0xFC63, 0xFD14),
    6: (0xFC75, 0xFC75), 7: (0xFC83, 0xFC83), 8: (0xFC83, 0xFC83)}


def sprite_layout(rom, addr):
    """-> [(dx, dy, tile, attributes, 16x16?)] of the layout at $00:addr."""
    i = addr - 0x8000
    bits = rom[i] | rom[i + 1] << 8
    i += 2
    out = []
    while not (rom[i] == 0x80 and rom[i + 1] == 0x00):
        dx = rom[i] | rom[i + 1] << 8
        dx -= 0x10000 if dx >= 0x8000 else 0
        dy = rom[i + 2] - (256 if rom[i + 2] >= 128 else 0)
        out.append((dx, dy, rom[i + 3], rom[i + 4], (bits >> (2 * len(out) + 1)) & 1))
        i += 5
    return out


def _placements(lay):
    """-> [(tile, x, y, hflip)] per 8x8 tile shown, x/y from the layout's top-left."""
    x0 = min(dx for dx, *_ in lay)
    y0 = min(dy for _, dy, *_ in lay)
    out = []
    for dx, dy, t, at, large in lay:
        w = 16 if large else 8
        parts = [(0, 0, t)] + ([(8, 0, t + 1), (0, 8, t + 16), (8, 8, t + 17)] if large else [])
        for px, py, tt in parts:
            flip = bool(at & 0x40)
            if flip:
                px = w - 8 - px
            assert not at & 0x80
            out.append((tt, dx - x0 + px, dy - y0 + py, flip))
    return out


def small_view_image(angle, w, h, right=False, full_ends=False):
    """The taxi at an angle for a w x h far view, as palette indices (each fills its box, as the
    game's do)."""
    return rival_image(angle, flat=0.85, box=(w, h), min_h=max(4, round(h * 0.7)), right=right,
                       full_ends=full_ends)


def write_small_views(rom, bank=None, right=False, table=None, full_ends=False):
    bank = bank or car_bank()
    offs, sizes = table or view_table(rom)
    pics = []
    for cls, first, angles in SMALL_VIEWS:
        for k, angle in enumerate(angles):
            i = first + k
            end = angle in (0, 180) and not full_ends
            lay = sprite_layout(rom, SMALL_LAYOUTS[cls][1 if end else 0])
            place = _placements(lay)
            w = max(x for _, x, _, _ in place) + 8
            h = max(y for _, _, y, _ in place) + 8
            q = small_view_image(angle, w, h, right, full_ends)     # (palette indices)
            n = sizes[i] // 32
            tiles = {}
            for tt, x, y, flip in place:
                if tt not in tiles:
                    t = q[y:y + 8, x:x + 8]
                    tiles[tt] = t[:, ::-1] if flip else t
            assert all(t % 16 < n and t < 32 for t in tiles), (i, n, sorted(tiles))
            off = lorom(bank, offs[i])
            for tt, t in tiles.items():
                o = off + (sizes[i] if tt >= 16 else 0) + 32 * (tt % 16)
                rom[o:o + 32] = enc4(t)
            # what the game will show, for the preview
            shown = np.zeros((h, w), np.uint8)
            for tt, x, y, flip in place:
                t = tiles[tt][:, ::-1] if flip else tiles[tt]
                m = t > 0
                shown[y:y + 8, x:x + 8][m] = t[m]
            pics.append((i, shown))
    return pics


# The rivals' views and the car-select spin, as the game draws them, had the driver in the
# wrong place twice over:
# - Every view turned right is a left one flipped by the hardware, which put him in the right
#   seat. So each car gets a second set (FLIP_BANK + car), its side views drawn from the
#   turntable turned right and stored mirrored, so the flip shows them the right way round.
# - Dead behind and dead ahead (the views marked in the bitmap at $00:F330) were half a car,
#   mirrored by their sprite layout, so he had to sit in the middle. For the taxis the
#   routine now skips that test ($00:F2A9; $00 is 0 for them, 3 for the generic cars, whose
#   own views keep it), so they're drawn with the side views' layouts, whole, with him in his
#   seat. They need more bytes than their slots in the car's bank, so the views move: both
#   sets go in banks of their own (VIEW_BANK + car, FLIP_BANK + car) at new offsets
#   (VIEW_TABLE: the shared offset and size tables at $02:FDCB and $02:FEB3, rewritten).
# The rival routine took the views' bank as the car's index + 8 ($00:F2EE: LDA $1131,x;
# CLC; ADC #$08; STA $0AF0); a routine in bank $13 now picks VIEW_BANK or, when the view is
# drawn flipped ($24 negative, as the routine reads it at $F2B0), FLIP_BANK. The views in the
# car's own bank stay (the list icons and the lives icon are read from there directly).
FLIP_BANK = 0x14                            # banks $14-$17
VIEW_BANK = 0x18                            # banks $18-$1B
BANK_HOOK = 0xF2EE
BANK_CODE = 0x138D00
END_HOOK = 0xF2A9                           # LDA $F330,y; BIT $02; (BNE $F2B6)
END_CODE = 0x138D20
END_VIEWS = {0: 0, 12: 0, 13: 1, 25: 1, 26: 2, 38: 2, 39: 3, 45: 3, 46: 4, 50: 4, 51: 5, 53: 5}
SIDE_TILES = {0: 12, 1: 12, 2: 8, 3: 6, 4: 3, 5: 2}      # tiles per DMA row, side layouts


def new_view_table(orig):
    offs, sizes = orig
    new_sizes = [32 * SIDE_TILES[END_VIEWS[i]] if i in END_VIEWS else sizes[i] for i in range(58)]
    new_offs, o = [], 0x8000
    for sz in new_sizes:
        new_offs.append(o)
        o += 2 * sz
    assert o <= 0x10000, hex(o)
    return new_offs, new_sizes


def write_view_table(rom, table):
    offs, sizes = table
    for i in range(58):
        rom[TABLE_OFFS + 2 * i:TABLE_OFFS + 2 * i + 2] = offs[i].to_bytes(2, "little")
        rom[TABLE_SIZES + i] = sizes[i] // 2


def write_view_banks(rom, table):
    for base, right in ((VIEW_BANK, False), (FLIP_BANK, True)):
        bank = EXTRA_CARS[CAR]["view_banks"][right] if CAR in EXTRA_CARS else base + CAR
        dst = lorom(bank, 0x8000)
        assert set(rom[dst:dst + 0x8000]) == {0xFF}, f"bank ${bank:02X} not free"
        write_rivals(rom, bank=bank, right=right, table=table, full_ends=True)
        write_small_views(rom, bank=bank, right=right, table=table, full_ends=True)
    for base, menu, right in ((VIEW_BANK, MENU_BANK, False), (FLIP_BANK, MENU_FLIP_BANK, True)):
        if CAR in EXTRA_CARS:
            src, dst = EXTRA_CARS[CAR]["view_banks"][right], EXTRA_CARS[CAR]["menu_banks"][right]
        else:
            src, dst = base + CAR, menu + CAR
        s, d = lorom(src, 0x8000), lorom(dst, 0x8000)                # the menu banks
        assert set(rom[d:d + 0x8000]) == {0xFF}, f"bank ${dst:02X} not free"
        rom[d:d + 0x8000] = rom[s:s + 0x8000]
        write_rivals(rom, bank=dst, right=right, table=table, full_ends=True, spin=True)


def write_view_hooks(rom):
    code = bytes.fromhex(
        "bf31117e"          # LDA $7E1131,X    the machine's car (DB is $02 here)
        "18" "6914"         # CLC; ADC #$14    the flipped views' bank
        "2424" "3002"       # BIT $24; BMI +2  flipped?
        "6904"              # ADC #$04         else the others'
        "8ff00a7e"          # STA $7E0AF0
        "6b")               # RTL
    c = _rom_addr(BANK_CODE)
    assert len(code) <= END_CODE - BANK_CODE and set(rom[c:c + len(code)]) == {0xFF}
    rom[c:c + len(code)] = code
    i = BANK_HOOK - 0x8000
    assert rom[i:i + 9] == bytes.fromhex("bd31111869088df00a"), rom[i:i + 9].hex()
    a = BANK_CODE
    rom[i:i + 9] = bytes([0x22, a & 0xFF, (a >> 8) & 0xFF, a >> 16]) + bytes([0xEA] * 5)
    code = _assemble([
        "a500", ("f0", ":taxi"),            # LDA $00; BEQ taxi
        "da", "bb",                         # PHX; TYX
        "bf30f300",                         # LDA $00F330,X   the end-view bitmap
        "fa", "2502", "6b",                 # PLX; AND $02 (as BIT did); RTL
        ":taxi",
        "a900", "6b"])                      # LDA #0 (never an end view); RTL
    c = _rom_addr(END_CODE)
    assert set(rom[c:c + len(code)]) == {0xFF}
    rom[c:c + len(code)] = code
    i = END_HOOK - 0x8000
    assert rom[i:i + 7] == bytes.fromhex("b930f32402d006"), rom[i:i + 7].hex()
    a = END_CODE
    rom[i:i + 5] = bytes([0x22, a & 0xFF, (a >> 8) & 0xFF, a >> 16, 0xEA])     # JSL; NOP; (BNE)


# ------------------------------------------------------------------ the generic cars

# The generic cars (the many machines that aren't one of the four) become Crazy Taxi's
# sedan (ct_models.TRAFFIC). Their 57 views are numbered like the rivals' (by distance class
# and angle, the same view table lookup) but have tables of their own, offsets at $02:FE3F
# and bytes per DMA row at $02:FEEC, and their own sprite layouts ($00:FAF1 entries 27 on for
# the side views, 45 on for the ends, which stay mirrored halves); their source bank is WRAM
# $7E. The boot expands their tiles there from 3 bits a pixel ($03:9680, the list at
# $03:96DC): three blocks, DRONE_SRC. So each view's tiles are cut from the sedan at its
# layout's size, as the far views are, and written back in 3bpp: 8 colours, entries 0-7 of
# sprite palettes 0-2 (a car takes one of them). Entries 1-3 are also the race's text
# (black, white, its colour) and palette 2's 7 an effect; 4-6 are only the generic cars', so
# those become each palette's paint (light, dark) and glass. The sedan's paint is rendered in
# a marker colour (ct_models.PAINT) and found by it.
DRONE_OFFS, DRONE_SIZES = 0x17E3F, 0x17EEC
DRONE_SRC = [(0x2000, 252, 0x6D100), (0x4000, 249, 0x6E8A0), (0x6000, 189, 0x14E00)]
DRONE_MODEL = "sedan"
LAYOUT_TABLE = 0xFAF1                       # $00:FAF1: sprite layout pointers
DRONE_SIDE, DRONE_END = 27, 45              # its entries for the generic cars, + class
DRONE_PALETTES = 0x7CD00                    # sprite palettes 0-2, + 0x20 each
DRONE_COLOURS = {                           # palette -> entries 4-6: paint light, dark; glass
    0: ((232, 64, 56), (144, 24, 24), (96, 104, 120)),
    1: ((88, 136, 232), (32, 56, 152), (96, 104, 120)),
    2: ((224, 224, 216), (144, 144, 152), (72, 80, 96)),
}
DRONE_OLD_COLOURS = {0: "ff37387e1049", 1: "ff03f34f6a26", 2: "f87fbf3a5601"}
ALL_VIEWS = [(0, 0, ANGLES), (1, 13, ANGLES)] + SMALL_VIEWS


def drone_quantize(img):
    """RGBA -> generic-car palette indices: paint 4 (lit) or 5 (shaded), else black 1,
    glass/trim grey 6, white 2, or the lights 7 (the palettes' amber)."""
    r, g, b = (img[..., k] for k in range(3))
    paint = (np.minimum(r, b) - g) > 0.35 * np.maximum(np.maximum(r, b), 1)
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    warm = (r > b + 50) & (r > 110)
    other = np.where(warm, 7, np.where(lum < 56, 1, np.where(lum < 172, 6, 2)))
    idx = np.where(paint, np.where((r + b) / 2 > 186, 4, 5), other)
    return np.where(img[..., 3] >= 0.5, idx, 0).astype(np.uint8)


def enc3(t):
    """8x8 indices 0-7 -> 24 bytes: planes 0 and 1 by row, then plane 2."""
    out = bytearray(24)
    for y in range(8):
        for x in range(8):
            v, sh = int(t[y, x]), 7 - x
            out[2 * y] |= (v & 1) << sh
            out[2 * y + 1] |= ((v >> 1) & 1) << sh
            out[16 + y] |= ((v >> 2) & 1) << sh
    return bytes(out)


def _drone_rom(addr):
    for dst, n, src in DRONE_SRC:
        if dst <= addr < dst + 32 * n:
            assert (addr - dst) % 32 == 0
            return src + 24 * ((addr - dst) // 32)
    raise ValueError(hex(addr))


def drone_layout(rom, cls, end):
    i = LAYOUT_TABLE - 0x8000 + 2 * ((DRONE_END if end else DRONE_SIDE) + cls)
    return sprite_layout(rom, rom[i] | rom[i + 1] << 8)


def write_drones(rom):
    offs = [rom[DRONE_OFFS + 2 * j] | rom[DRONE_OFFS + 2 * j + 1] << 8 for j in range(57)]
    sizes = [rom[DRONE_SIZES + j] * 2 for j in range(57)]
    pics = []
    for cls, first, angles in ALL_VIEWS:
        for k, angle in enumerate(angles):
            j = first + k
            end = j in END_VIEWS
            place = _placements(drone_layout(rom, cls, end))
            w = max(x for _, x, _, _ in place) + 8
            h = max(y for _, _, y, _ in place) + 8
            min_h = 22 if cls == 0 else max(4, round(h * 0.7))
            q = drone_quantize(rival_rgba(angle, flat=0.85 if cls else 1.0, box=(w, h), min_h=min_h))
            n = sizes[j] // 32
            tiles = {}
            for tt, x, y, flip in place:
                if tt not in tiles:
                    t = q[y:y + 8, x:x + 8]
                    tiles[tt] = t[:, ::-1] if flip else t
            assert all(t % 16 < n and t < 32 for t in tiles), (j, n, sorted(tiles))
            for tt, t in tiles.items():
                a = _drone_rom(offs[j] + (sizes[j] if tt >= 16 else 0) + 32 * (tt % 16))
                rom[a:a + 24] = enc3(t)
            shown = np.zeros((h, w), np.uint8)
            for tt, x, y, flip in place:
                t = tiles[tt][:, ::-1] if flip else tiles[tt]
                m = t > 0
                shown[y:y + 8, x:x + 8][m] = t[m]
            pics.append((j, shown))
    for pal, cols in DRONE_COLOURS.items():
        a = DRONE_PALETTES + 0x20 * pal + 8
        assert rom[a:a + 6].hex() == DRONE_OLD_COLOURS[pal], rom[a:a + 6].hex()
        rom[a:a + 6] = b"".join(rgb15(c).to_bytes(2, "little") for c in cols)
    return pics


# ------------------------------------------------------------------ the car list's icons

# The car-select list shows each car not highlighted as background tiles (BG2), and practice
# mode's rival list shows a smaller one (BG1): both are uploaded from the car's rival views,
# the 32x32 group's side view ($08:D5E0, drawn as a 40x24 picture of 5x3 tiles: row A's
# tiles 0-4, row B's 0-4, then A5 A6 A7 B5 B6; B7 is the next view's first tile) and the
# 24x16 group's ($08:E860, 3x2). They use the menu's own, darker copy of palette 4, at ROM
# $76180.
BIG_ICON, SMALL_ICON = 0xD5E0, 0xE860      # in the car's bank
MENU_PALETTE = 0x76180                      # + 0x20 per car
MENU_DIM = 0.65                 # the menu's copy is about this much darker than the race's


def icon_images():
    big = rival_image(90, box=(40, 24), min_h=17)
    small = rival_image(90, box=(24, 16), min_h=11)
    return big, small


def write_icons(rom):
    big, small = icon_images()
    BIG, SMALL = lorom(car_bank(), BIG_ICON), lorom(car_bank(), SMALL_ICON)
    menu = EXTRA_CARS[CAR]["menu_pal"] if CAR in EXTRA_CARS else MENU_PALETTE + 0x20 * CAR
    rows = tiles_of(big)                    # 3 rows of 5
    a = rows[0] + rows[2][:3]               # A0-A4, A5-A7
    b = rows[1] + rows[2][3:]               # B0-B4, B5-B6
    for j, t in enumerate(a):
        rom[BIG + 32 * j:BIG + 32 * j + 32] = enc4(t)
    for j, t in enumerate(b):
        rom[BIG + 0x100 + 32 * j:BIG + 0x100 + 32 * j + 32] = enc4(t)
    rows = tiles_of(small)                  # 2 rows of 3
    for r, off in ((0, SMALL), (1, SMALL + 0x60)):
        for j, t in enumerate(rows[r]):
            rom[off + 32 * j:off + 32 * j + 32] = enc4(t)
    for i, c in enumerate(palette()):
        if c is None:
            continue
        dim = tuple(v * MENU_DIM for v in c)
        rom[menu + 2 * i:menu + 2 * i + 2] = rgb15(dim).to_bytes(2, "little")
    return big, small


# ------------------------------------------------------------------ the jump

# Off a jump plate the player's car isn't drawn from its race poses at all: the race start
# uploads an airborne view from ROM $0E:E200 (one per car, 0x180 apart, the Blue Falcon's
# first) to sprite tiles 128-133 / 144-149, a mirrored 24x32 half like the rivals' straight-
# behind views, and the game shows it while the car is in the air.
JUMP = lorom(0x0E, 0xE200)                  # + 0x180 per car


def jump_image():
    return quantize(symmetric(view(REAR_CENTRED, 44, 32, (48, 32))))


def write_jump(rom):
    img = jump_image()
    J = EXTRA_CARS[CAR]["jump"] if CAR in EXTRA_CARS else JUMP + 0x180 * CAR
    rows = tiles_of(img[:, :24])                # the stored left half: 4 rows of 3 tiles
    for j, t in enumerate(rows[0] + rows[2]):   # DMA row A
        rom[J + 32 * j:J + 32 * j + 32] = enc4(t)
    for j, t in enumerate(rows[1] + rows[3]):   # DMA row B
        rom[J + 0xC0 + 32 * j:J + 0xC0 + 32 * j + 32] = enc4(t)
    return img


# ------------------------------------------------------------------ the lives icon

LIVES = [(0xEAA0, 0), (0xEAE0, 1)]          # in the car's bank: top tiles, bottom tiles


def lives_image():
    """The taxi from behind, 16 x 13 (the HUD icon is one 16x16 sprite), without the driver
    (the user's pick: at this size he was only a dark smudge on the centre line)."""
    out = np.zeros((16, 16, 4))
    out[3:] = shrink(no_driver(REAR), 16, 13, bbox(frames()[REAR]))
    return quantize(symmetric(out))


def write_lives(rom):
    img = lives_image()
    rows = tiles_of(img)
    for a, r in LIVES:
        off = lorom(car_bank(), a)
        for j, t in enumerate(rows[r]):
            rom[off + 32 * j:off + 32 * j + 32] = enc4(t)
    return img


# ------------------------------------------------------------------ tyre smoke (the flames)

# The game draws four 8x8 flame sprites (palette 1) at the car's engines, the Blue Falcon's
# from code at $00:C560-C8E7: positions per pose, four (x, y) pairs from the car's top-left,
# at ROM $14630 ($02:C630; the other cars' tables follow), five poses: hard turn one way,
# lean, straight, lean, hard turn the other way (the pose number -> entry table is $00:C755).
# The first two of each are the lower flames, drawn in front of the other two. On the taxi
# they're tyre smoke instead:
#  * at the rear tyres (the bottom corners of each pose: the hard turn and lean below are
#    the turntable's nose-left poses, the other two their mirror images);
#  * dark grey: the flames' tiles (354, 355, 370: round blobs) use palette 1's colours 12-14
#    and nothing else does; 13 and 14 are fixed (ROM $7CD3A), 12 is recomputed every frame
#    from the speed (the flame's heat, $00:C611 -> $0638), which is replaced by a fixed grey;
#  * under the car (the road's shadow is background, so any sprite is above it): the flames
#    have OAM slots 60-63 to themselves, which come before the car's (64+; the lower slot wins).
#    They move to 124-127: every OAM buffer address the code uses ($02F0-$02FF ->
#    $03F0-$03FF) and their high-table byte ($040F -> $041F). Those slots are the third of the
#    rivals' shadows, which the shadow routine ($00:C340) draws three a frame, for cars 2, 6
#    and 10 on even frames, 4, 8 and 12 on odd ones, at slots 116-127; in Mesen that third
#    shadow never showed in 5900 frames of racing, so cars 10 and 12 lose their shadows (the
#    two calls are NOPed) and the smoke gets the slots. The
#    code at $C891 that borrows those slots for another effect, when the flames are off
#    ($040F = $FF), moves with them, so the hand-over still works. (The game's start-up writes
#    of $FF to $040F stay: they keep the old slots hidden.)
FLAMES = 0x14630                            # the old positions (no longer read for the taxi)
FLAME_CODE = (0xC560, 0xC8E8)               # bank 0
THIRD_SHADOW = (0xC355, 0xC366)             # JSR $C36C for cars 10 and 12
FLAME_ROUTINES = 0xBE96                     # $00:BE96: the four cars' flame placement routines
RACE_END_HIDE = (0x9A2E, 0x9B46)            # STA $040F at the finish and on a loss
HEAT_COLOUR = 0xC611                        # JSR $C61C; STA $0638; XBA; STA $0639 (10 bytes)
PAL1 = 0x7CD20
SMOKE = [(12, 12, 13), (9, 9, 10), (6, 6, 7)]   # colours 12-14 (0-31): centre, middle, edge

# Where the smoke goes. The game picks the flame positions by the car's turn state $DD
# (5 straight; 4, 3, 2 the three lean steps and 1 the hard turn to the left, as the car's
# sprite shows them; 6-10 the same to the right, mirrored; 0 and 10 the slide; $80/$81, read
# as 11/12, the drift), but through the index table at $00:C755, which gives the lean steps
# the straight positions (the Blue Falcon's engines hardly move), and another car shares it.
# So the lookup is replaced: a routine in bank $12 turns $DD straight into an offset into a
# table of 13 entries there (SMOKE_TABLE), one per state, each placed at that pose's rear
# corners (the bottom-left and bottom-right of its picture), so the smoke turns with the car.
SMOKE_TABLE = 0x138800                      # 13 x 8 bytes, 0x80 per car
SMOKE_INDEX = 0x138A00                      # X = state * 8 + car * 0x80
SMOKE_JSL = 0xC68C                          # REP #$21; LDX $C755,y -> JSL; NOP
SMOKE_LDA = [0xC691, 0xC69A, 0xC6A3, 0xC6AC]    # LDA $02:C630+2k,x -> LDA SMOKE_TABLE+2k,x
STATE_POSES = ["slide", "hard", "lean3", "lean2", "lean1", "lean1",
               "lean1", "lean2", "lean3", "hard", "slide", "drift", "drift"]
MIRRORED = {6, 7, 8, 9, 10, 12}


def _rom_addr(a):
    return lorom(a >> 16, a & 0xFFFF)


def smoke_corners(img):
    """-> the lower-left and lower-right smoke puffs' top-left corners and the upper ones'."""
    op = img > 0
    third = 16
    bl = np.nonzero(op[:, :third].any(1))[0].max()          # each side's lowest row
    br = np.nonzero(op[:, 48 - third:48].any(1))[0].max()
    ll = np.nonzero(op[bl - 4:bl + 1].any(0))[0].min()      # and its outermost column there
    rr = np.nonzero(op[br - 4:br + 1, :48].any(0))[0].max()
    return [(ll + 1, bl - 2), (rr - 8, br - 2), (ll - 2, bl - 4), (rr - 5, br - 4)]


def _mirror(pairs):
    (a, b, c, d) = [(40 - x, y) for x, y in pairs]
    return [b, a, d, c]


def smoke_table():
    imgs = player_images()
    out = []
    for k, pose in enumerate(STATE_POSES):
        pairs = smoke_corners(imgs[pose])
        out.append(_mirror(pairs) if k in MIRRORED else pairs)
    return out


def write_smoke_table(rom):
    t = _rom_addr(SMOKE_TABLE) + 0x80 * CAR
    assert set(rom[t:t + 0x68]) == {0xFF}, "bank $13 table space not free"
    for e, pairs in enumerate(smoke_table()):
        for p, (x, y) in enumerate(pairs):
            o = t + 8 * e + 2 * p
            # the code adds (y << 8 | x) to the car's position as one 16-bit word, so a
            # negative x borrows from y: store y - 1 to land on y
            rom[o] = x & 0xFF
            rom[o + 1] = (y - (1 if x < 0 else 0)) & 0xFF


def write_flames(rom):
    r = _rom_addr(SMOKE_INDEX)
    code = _assemble([
        "c221",                             # REP #$21 (16-bit A, carry clear)
        "af520000", "290300", "eb", "4a",   # LDA $000052; AND #3; XBA; LSR   (car * 0x80)
        "48", "98", "0a", "0a", "0a",       # PHA; TYA; ASL; ASL; ASL         (state * 8)
        "18", "6301", "aa", "68",           # CLC; ADC 1,S; TAX; PLA
        "18", "6b"])                        # CLC; RTL
    assert set(rom[r:r + len(code)]) == {0xFF}
    rom[r:r + len(code)] = code
    i = SMOKE_JSL - 0x8000
    assert rom[i:i + 5] == bytes.fromhex("c221be55c7"), rom[i:i + 5].hex()
    j = SMOKE_INDEX
    rom[i:i + 5] = bytes([0x22, j & 0xFF, (j >> 8) & 0xFF, j >> 16, 0xEA])
    for k, a in enumerate(SMOKE_LDA):
        i = a - 0x8000
        assert rom[i] == 0xBF and rom[i + 3] == 0x02, rom[i:i + 4].hex()
        v = SMOKE_TABLE + 2 * k
        rom[i + 1:i + 4] = bytes([v & 0xFF, (v >> 8) & 0xFF, v >> 16])
    # slots 60-63 -> 124-127 (absolute operands in the flame code)
    ops = {0x8D, 0x8E, 0x8C, 0x9C, 0xAD, 0xAE}
    moved = 0
    for a in range(*FLAME_CODE):
        i = a - 0x8000
        if rom[i] in ops and rom[i + 2] == 0x02 and rom[i + 1] >= 0xF0:
            rom[i + 2] = 0x03
            moved += 1
        elif rom[i] in ops and rom[i + 2] == 0x04 and rom[i + 1] == 0x0F:
            rom[i + 1] = 0x1F
            moved += 1
    assert moved == 49, moved                   # all of them, checked by disassembly
    # every car places its flames with its own routine (picked from a table by car index and
    # run with JMP ($00E6)): the Blue Falcon's four from the table above, the Wild Goose's
    # three, the Golden Fox's four from another table, the Fire Stingray's two. All four now
    # use the Blue Falcon's, which reads each car's own smoke table.
    i = FLAME_ROUTINES - 0x8000
    assert rom[i:i + 8] == bytes.fromhex("8cc6bbc6e7c616c7"), rom[i:i + 8].hex()
    rom[i:i + 8] = bytes.fromhex("8cc6") * 4
    # the race's end hides the flames once (LDA #$FF; STA $040D; STA $040F) when the player
    # finishes or loses; point those at the smoke's slots too, or it stays after the finish
    for a in RACE_END_HIDE:
        i = a - 0x8000
        assert rom[i:i + 3] == bytes.fromhex("8d0f04"), rom[i:i + 3].hex()
        rom[i + 1] = 0x1F
    for a in THIRD_SHADOW:
        i = a - 0x8000
        assert rom[i:i + 3] == bytes.fromhex("206cc3"), rom[i:i + 3].hex()
        rom[i:i + 3] = bytes([0xEA, 0xEA, 0xEA])      # NOP x3
    # fixed grey instead of the speed's heat colour
    i = HEAT_COLOUR - 0x8000
    assert rom[i:i + 10] == bytes.fromhex("201cc68d3806eb8d3906"), rom[i:i + 10].hex()
    c = rgb15(tuple(v * 255 / 31 for v in SMOKE[0]))
    rom[i:i + 10] = bytes([0xA9, c & 0xFF, 0x8D, 0x38, 0x06, 0xA9, c >> 8, 0x8D, 0x39, 0x06])
    for k, col in enumerate(SMOKE):
        v = rgb15(tuple(v * 255 / 31 for v in col))
        rom[PAL1 + 2 * (12 + k):PAL1 + 2 * (12 + k) + 2] = v.to_bytes(2, "little")


# ------------------------------------------------------------------ the pose table

# Part of the pose table: the centre column's top tile per pose (lean 3, 2, 1 left,
# straight, lean 1, 2, 3 right; bit 0 = mirrored) and each pose's left and right columns
# (top, bottom tile). The straight entries become the first lean step's (see POSES).
POSE_CENTRE = 0x17CD9                       # e4 e2 e0 ce e1 e3 e5
POSE_STRAIGHT = 0x17CEC                     # a0 c0 a1 c1 (left 160/192, right the same mirrored)
POSE_STRAIGHT_2 = 0x17CD5                   # the same again (not seen used), so 160/192 are free


def write_pose_table(rom):
    if SOURCE != "turntable":
        return
    assert rom[POSE_CENTRE:POSE_CENTRE + 7] == bytes.fromhex("e4e2e0cee1e3e5"), rom[POSE_CENTRE:POSE_CENTRE + 7].hex()
    assert rom[POSE_STRAIGHT:POSE_STRAIGHT + 4] == bytes.fromhex("a0c0a1c1"), rom[POSE_STRAIGHT:POSE_STRAIGHT + 4].hex()
    assert rom[POSE_STRAIGHT_2:POSE_STRAIGHT_2 + 4] == bytes.fromhex("a0c0a1c1")
    # centre top: 224, unmirrored, for straight and the first lean step both ways (they're all
    # the straight-behind picture now, so the driver stays in his seat)
    rom[POSE_CENTRE + 3] = rom[POSE_CENTRE + 4] = 0xE0
    rom[POSE_STRAIGHT:POSE_STRAIGHT + 4] = bytes.fromhex("a2c2a8c8")   # 162/194, 168/200
    rom[POSE_STRAIGHT_2:POSE_STRAIGHT_2 + 4] = bytes.fromhex("a2c2a8c8")


# The centre column's top tile (the roof, light bar and driver) isn't part of a pose's entry:
# the routine at $00:F6BA picks it from that list by the game's own lean counter $DE, which
# eases after the turn state $DD; it's called when $DE changes ($F6A9) and on a full redraw
# after a crash or spin ($F693). On the Blue Falcon that's its cockpit sliding over; on the
# taxi the roof then sat on another pose's body for a while after every turn (the straight
# body under lean 3's roof: a doubled light bar). So $F6BA becomes a JSL to a routine in
# bank $12 that picks the list entry that belongs to the pose ($DD 2-8 -> entries 0-6; the
# other states, hard turn, slide and drift, have their own centre top in their entry, so it
# draws nothing for them), and $F6A9 calls it when $DD changes instead of $DE.
CENTRE_TOP_CALL = 0xF6A9                    # LDA $00DE -> LDA $00DD (then CMP $10F3 ... JSR $F6BA)
CENTRE_TOP = 0xF6BA                         # SEP #$30; LDA $11E1 -> JSL; RTS
CENTRE_TOP_CODE = 0x12E080


def centre_top_code():
    """The routine at CENTRE_TOP_CODE (65816, called with JSL, any register sizes)."""
    ops = [
        "08",           # PHP
        "e230",         # SEP #$30
        "addd00",       # LDA $00DD            the turn state
        "38e902",       # SEC; SBC #2
        "c907",         # CMP #7
        ("b0", "done"),  # BCS done            not straight or a lean
        "aa",           # TAX
        "ade111",       # LDA $11E1            sprites in the centre top
        ("f0", "done"),  # BEQ done
        "8512",         # STA $12
        "bdf111",       # LDA $11F1,X          the list entry's offset, as at $F6C6
        "c230", "29ff00", "18", "69501d", "aa",   # REP #$30; AND #$FF; CLC; ADC #$1D50; TAX
        "a00000",       # LDY #0               slot 64 on
        "e220",         # SEP #$20
        "loop",
        "bd0200", "990203", "bd0300", "990303",   # tile and attributes, as at $F738
        "c612",         # DEC $12
        ("f0", "done"),  # BEQ done
        "e8e8e8e8", "c8c8c8c8",                   # INX x4; INY x4
        ("80", "loop"),  # BRA loop
        "done",
        "28",           # PLP
        "6b",           # RTL
    ]
    labels, pc = {}, 0
    for op in ops:
        if isinstance(op, tuple):
            pc += 2
        elif op in ("loop", "done"):
            labels[op] = pc
        else:
            pc += len(op) // 2
    out = bytearray()
    for op in ops:
        if isinstance(op, tuple):
            rel = labels[op[1]] - (len(out) + 2)
            assert -128 <= rel < 128
            out += bytes([int(op[0], 16), rel & 0xFF])
        elif op not in labels:
            out += bytes.fromhex(op)
    return bytes(out)


def write_centre_top(rom):
    code = centre_top_code()
    c = _rom_addr(CENTRE_TOP_CODE)
    assert set(rom[c:c + len(code)]) == {0xFF}, "bank $12 code space not free"
    rom[c:c + len(code)] = code
    i = CENTRE_TOP_CALL - 0x8000
    assert rom[i:i + 3] == bytes.fromhex("adde00"), rom[i:i + 3].hex()
    rom[i + 1] = 0xDD
    i = CENTRE_TOP - 0x8000
    assert rom[i:i + 5] == bytes.fromhex("e230ade111"), rom[i:i + 5].hex()
    a = CENTRE_TOP_CODE
    rom[i:i + 5] = bytes([0x22, a & 0xFF, (a >> 8) & 0xFF, a >> 16, 0x60])


# ------------------------------------------------------------------ the driver sprite

# Turning right, the game shows the left-turn poses mirrored by the hardware, which would
# move a driver drawn into them to the right-hand seat. So the poses are drawn without him
# and he's a 16x16 sprite of his own in front of the car (OAM slot 60, before the car's
# 64-71: the engine flames' before the smoke moved to 124-127; the game's effects, which use
# 48-63, can still take it, so he only takes it when it's hidden or his): every frame, after
# the game has drawn the
# player's car ($00:F338 calls $F4E9, then $F34C), a routine in bank $12 puts him at the
# car's slot 64 (the first of its sprites) plus an offset per turn state, in one of three
# looks: straight behind, turning left (his near side) and turning right (the far side),
# each cut from the turntable where he shows (DRIVER_ONLY). When slot 64 isn't one of the
# race poses' first tiles (the jump view, an explosion...), is off screen, or the car's
# sprites aren't uploaded this frame (after the finish), he's hidden.
DRIVER_HOOK = 0xF34C                        # SEP #$30; LDA $1C -> JSL
DRIVER_CODE = 0x12E100
DRIVER_TABLES = 0x138C00                    # per car (0x28 apart): tile, dx, dy (13 each)
DRIVER_SHOW = 0x138CA0                      # the tiles to show him on, then car * 0x28
DRIVER_SLOT = 60
# Bie-Bar (biebar.py) rides on Axel's car ($52 = 0) with Gena at the wheel: her placement is a
# fifth table, DRIVER_EXTRA on from DRIVER_TABLES (sedan.py has the routine read the car as 4
# while its flag is set).
DRIVER_EXTRA = 0xB8
DRIVER_OAM = 0x200 + 4 * DRIVER_SLOT        # (sound_viz's NMI hides him after each upload)
DRIVER_LOOKS = {"straight": (REAR, "lean1", 160), "left": (41, "hard", 192),
                "right": (33, "hard", 206)}  # look: frame, pose it's placed like, tile
# Per turn state (as STATE_POSES): look, the frame he's placed by (a right turn's is 74 minus
# the left's), the pose whose picture placement it follows.
DRIVER_STATES = [("left", 45, "slide"), ("left", 41, "hard"), ("left", 40, "lean3"),
                 ("left", 39, "lean2"), ("straight", 37, "lean1"), ("straight", 37, "lean1"),
                 ("straight", 37, "lean1"), ("right", 35, "lean2"), ("right", 34, "lean3"),
                 ("right", 33, "hard"), ("right", 29, "slide"), ("left", 41, "drift"),
                 ("right", 33, "drift")]
SLOT64 = {k: (16, 0) for k in range(2, 9)}  # where slot 64 is in each state's pose (else 0, 0)
SHOW_TILES = [224, 226, 228, 230, 234, 12, 76, 46, 110]


def _flat_mask(a):
    return (a[..., 0] < 8) & (a[..., 1] > 247) & (a[..., 2] < 8) & (a[..., 3] > 0)


def driver_layer(f, pose):
    """-> (RGBA picture with the driver, his coverage) for turntable frame f, in the pose's
    picture coordinates. A right-turn frame (f < REAR) is mirrored, placed like the left-turn
    poses and mirrored back, as the hardware shows the pose."""
    kw = dict(max_w=50, box=(50, 32)) if WIDE.get(pose, 48) > 48 else {}
    img, flat = frames()[f], frames()[DRIVER_ONLY[f]]
    right = f < REAR
    if right:
        img, flat = img[:, ::-1], flat[:, ::-1]
    m = np.zeros(flat.shape, np.uint8)
    m[..., 3] = _flat_mask(flat) * 255
    bb = bbox(img)
    pic, cov = placed(img, bb, **kw), placed(m, bb, **kw)[..., 3]
    if right:
        pic[:, :48], cov[:, :48] = pic[:, :48][:, ::-1].copy(), cov[:, :48][:, ::-1].copy()
    return pic, cov


def _corner(cov):
    ys, xs = np.nonzero(cov >= 0.5)
    assert xs.max() - xs.min() < 16 and ys.max() - ys.min() < 16, (xs.min(), xs.max(), ys.min(), ys.max())
    return xs.min(), ys.min()


def driver_looks():
    """-> {look: 16x16 palette indices}."""
    out = {}
    for look, (f, pose, _) in DRIVER_LOOKS.items():
        pic, cov = driver_layer(f, pose)
        x, y = _corner(cov)
        q = quantize(pic)
        q[cov < 0.5] = 0
        out[look] = q[y:y + 16, x:x + 16]
    return out


def driver_states():
    """-> [(tile, dx, dy)] per turn state, the offset from slot 64."""
    out = []
    for k, (look, f, pose) in enumerate(DRIVER_STATES):
        x, y = _corner(driver_layer(f, pose)[1])
        sx, sy = SLOT64.get(k, (0, 0))
        out.append((DRIVER_LOOKS[look][2], int(x) - sx, int(y) - sy))
    return out


def driver_tiles():
    vram = {}
    for look, img in driver_looks().items():
        t = DRIVER_LOOKS[look][2]
        for tile, b in ((t, img[:8, :8]), (t + 1, img[:8, 8:]), (t + 16, img[8:, :8]), (t + 17, img[8:, 8:])):
            vram[tile] = b
    return vram


def _assemble(ops):
    """Tiny assembler: hex strings, ("op", label) branches, and label names."""
    def is_label(op):
        return isinstance(op, str) and op.startswith(":")
    labels, pc = {}, 0
    for op in ops:
        if isinstance(op, tuple):
            pc += 2
        elif is_label(op):
            labels[op] = pc
        else:
            pc += len(op) // 2
    out = bytearray()
    for op in ops:
        if isinstance(op, tuple):
            rel = labels[op[1]] - (len(out) + 2)
            assert -128 <= rel < 128
            out += bytes([int(op[0], 16), rel & 0xFF])
        elif not is_label(op):
            out += bytes.fromhex(op)
    return bytes(out)


def driver_code():
    """The routine at DRIVER_CODE (called with JSL from DRIVER_HOOK)."""
    T = DRIVER_TABLES
    tile, dx, dy, show = T, T + 13, T + 26, DRIVER_SHOW
    mul = DRIVER_SHOW + len(SHOW_TILES)
    o = 0x200 + 4 * DRIVER_SLOT
    hi = 0x400 + DRIVER_SLOT // 4           # its high-table byte and bits
    shift = 2 * (DRIVER_SLOT % 4)

    def lng(a):
        return f"{a & 0xFF:02x}{(a >> 8) & 0xFF:02x}{a >> 16:02x}"

    def ab(a):
        return f"{a & 0xFF:02x}{a >> 8:02x}"
    looks = [t for _, _, t in DRIVER_LOOKS.values()]
    free = []
    for k, t in enumerate(looks):
        free += [f"c9{t:02x}", ("f0", ":free") if k < len(looks) - 1 else ("d0", ":done")]
    return _assemble([
        "08", "e230", "5a",                 # PHP; SEP #$30; PHY
        "ad" + ab(o + 1), "c9e0", ("b0", ":free"),             # slot hidden (y >= $E0)
        "ad" + ab(hi), f"29{1 << shift:02x}", ("d0", ":free"),  # or off screen (x >= 256)
        "ad" + ab(o + 2)] + free + [                             # or showing him
        ":free",
        "ad0203",                           # LDA $0302          slot 64's tile
        f"a2{len(SHOW_TILES) - 1:02x}",     # LDX #n-1
        ":chk",
        "df" + lng(show),                   # CMP show,X
        ("f0", ":ok"),
        "ca", ("10", ":chk"),               # DEX; BPL chk
        ("80", ":hide"),
        ":ok",
        # the NMI uploads the cars' sprites ($0300 is the player's, machine 0) only for the
        # first $4A / 2 machines of the list at $0DA0 (unless $50 = 0: then all of OAM);
        # after the finish the player's drops out of it and the car vanishes, so must he
        "a550", ("f0", ":listed"),          # LDA $50; BEQ listed
        "a44a",                             # LDY $4A
        ":next",
        "88", "88", ("30", ":hide"),        # DEY; DEY; BMI hide
        "b9a00d", ("d0", ":next"),          # LDA $0DA0,Y; BNE next
        ":listed",
        "a5dd",                             # LDA $DD
        ("10", ":state"),                   # BPL state
        "2901", "18", "690b",               # AND #1; CLC; ADC #11   ($80/$81 -> 11/12)
        ":state",
        "c90d", ("b0", ":hide"),            # CMP #13; BCS hide
        "48", "af520000", "2903", "aa",     # PHA; LDA $000052; AND #3; TAX
        "bf" + lng(mul), "18", "6301",      # LDA mul,X; CLC; ADC 1,S  (state + car * 0x28)
        "aa", "68",                         # TAX; PLA
        "ad0103", "c9e0", ("b0", ":hide"),  # LDA $0301; CMP #$E0; BCS hide
        "18", "7f" + lng(dy), "8d" + ab(o + 1),       # CLC; ADC dy,X; STA y
        "ad0003", "18", "7f" + lng(dx), "8d" + ab(o),  # LDA $0300; CLC; ADC dx,X; STA x
        "bf" + lng(tile), "8d" + ab(o + 2),            # LDA tile,X; STA tile
        "ad0303", "293e", "8d" + ab(o + 3),            # LDA $0303; AND #$3E; STA attributes
        "ad" + ab(hi), f"29{~(3 << shift) & 0xFF:02x}",   # 16x16, x < 256
        f"09{2 << shift:02x}", "8d" + ab(hi),
        ("80", ":done"),
        ":hide",
        "a9e0", "8d" + ab(o + 1),           # LDA #$E0; STA y
        ":done",
        "7a", "28", "e230", "a51c", "6b",   # PLY; PLP; SEP #$30; LDA $1C (as replaced); RTL
    ])


def write_driver_table(rom):
    states = driver_states()
    data = (bytes(t & 0xFF for t, _, _ in states) + bytes(x & 0xFF for _, x, _ in states)
            + bytes(y & 0xFF for _, _, y in states))
    c = _rom_addr(DRIVER_TABLES) + 0x28 * CAR
    assert set(rom[c:c + len(data)]) == {0xFF}, "bank $13 space not free"
    rom[c:c + len(data)] = data
    return states


def write_driver(rom):
    code = driver_code()
    shared = bytes(SHOW_TILES) + bytes(0x28 * k for k in range(4)) + bytes([DRIVER_EXTRA])
    for a, data in ((DRIVER_CODE, code), (DRIVER_SHOW, shared)):
        c = _rom_addr(a)
        assert set(rom[c:c + len(data)]) == {0xFF}, "space not free"
        rom[c:c + len(data)] = data
    i = DRIVER_HOOK - 0x8000
    assert rom[i:i + 4] == bytes.fromhex("e230a51c"), rom[i:i + 4].hex()
    a = DRIVER_CODE
    rom[i:i + 4] = bytes([0x22, a & 0xFF, (a >> 8) & 0xFF, a >> 16])


# ------------------------------------------------------------------ all of it

def write_palette(rom):
    base = EXTRA_CARS[CAR]["race_pal"] if CAR in EXTRA_CARS else PALETTE_ROM + 0x20 * CAR
    for i, c in enumerate(palette()):
        if c is None or i == TAIL:
            continue                                        # transparent; 7 is cycled by the game
        rom[base + 2 * i:base + 2 * i + 2] = rgb15(c).to_bytes(2, "little")


def apply(rom, log=print):
    cars = list(FZ_CARS) if SOURCE == "turntable" else [0]
    for c in cars:
        base = PALETTE_ROM + 0x20 * c
        ORIGINAL_PALETTES[c] = [None] + [rgb24(int.from_bytes(rom[base + 2 * i:base + 2 * i + 2], "little"))
                                         for i in range(1, 16)]
    # shared: the pose table, the roof and driver routines, the smoke code
    write_pose_table(rom)
    write_centre_top(rom)
    if SOURCE == "turntable":
        write_driver(rom)
        write_drift_loader(rom)
        write_same_setup(rom)
    write_flames(rom)
    global ORIG_VIEWS, VIEWS
    orig_views = view_table(rom)
    views = new_view_table(orig_views)
    ORIG_VIEWS, VIEWS = orig_views, views       # for sedan.py's extra car
    if SOURCE == "turntable":
        write_view_hooks(rom)
        write_view_table(rom, views)
    for c in cars:
        use_car(c)
        write_palette(rom)
        write_player(rom)
        if SOURCE == "turntable":
            write_driver_table(rom)
        rv = write_rivals(rom, table=orig_views)
        sv = write_small_views(rom, table=orig_views)   # before the lives and list icons, which
        write_lives(rom)                    # share views 52, 34 and 48 and keep their pictures
        if SOURCE == "turntable":
            write_view_banks(rom, views)
        write_icons(rom)
        write_jump(rom)
        write_smoke_table(rom)
        log(f"graphics: {FZ_NAMES[c]} -> {FZ_CARS[c]} ({ct_models.DRIVERS[FZ_CARS[c]]['name']}): "
            f"palette, {len(POSES)} race poses, driver sprite, {len(rv)} rival/car-select views, "
            f"{len(sv)} far views, "
            f"list icons, lives icon, jump view, tyre smoke")
    if SOURCE == "turntable":
        use_car(DRONE_MODEL)
        dv = write_drones(rom)
        log(f"graphics: generic cars -> {DRONE_MODEL}: {len(dv)} views, palettes 0-2 red, blue, white")
    use_car(0)


def preview(path, scale=4):
    """A sheet of everything drawn, in the SNES colours, for checking by eye."""
    pl = player_images()
    rv = [rival_image(ANGLES[i % 13], flat=0.85 if i >= 13 else 1.0) for i in range(26)]
    lv = lives_image()
    pal = np.array([(255, 0, 255)] + snes_pal()[1:], np.uint8)
    pal[TAIL] = (230, 30, 30)
    rows = [list(pl.values()), rv[:13], rv[13:], [lv]]
    W = max(sum(i.shape[1] + 4 for i in r) for r in rows)
    H = sum(max(i.shape[0] for i in r) + 4 for r in rows)
    sheet = np.full((H, W, 3), 96, np.uint8)
    y = 0
    for r in rows:
        x = 0
        for im in r:
            rgb = pal[im]
            rgb[im == 0] = (128, 128, 136)
            sheet[y:y + im.shape[0], x:x + im.shape[1]] = rgb
            x += im.shape[1] + 4
        y += max(i.shape[0] for i in r) + 4
    Image.fromarray(sheet).resize((W * scale, H * scale), Image.NEAREST).save(path)


if __name__ == "__main__":
    import sys
    preview(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "out", "taxi_sprites.png"))
