"""Crazy Taxi's four taxis, read from the PC (Steam) release's data files and exported as OBJ.

    python tools/ct_models.py export     # -> out/ct_models/<car>/<car>.obj + .mtl + textures
                                         #    (<car>_braking.obj: the same with brake lights on)
    python tools/ct_models.py preview    # -> out/ct_models/taxis.png (each taxi from 4 sides)
    python tools/ct_models.py turntable [car ...]  # -> <car>_turntable.png (the sprites' source)

The game folder defaults to E:/SteamLibrary/steamapps/common/Crazy Taxi; set CRAZY_TAXI_DIR to
change it. Everything here was worked out from the files (the GameCube write-ups describe a
different, GX-based format); the Steam release keeps the Dreamcast data, little-endian, in
data_little/.

polDC0.bin (cars, characters, props): models back to back, 8 spare bytes between them.
  model:  u32, u32, bounding sphere (4 floats: x, y, z, r), then meshes
  mesh:   0x50-byte header: 4 Dreamcast PowerVR words (parameter control word: list type in
          bits 24-26, 2 = translucent, 4 = punch-through; ISP word, top byte 0x83; TSP word:
          texture U and V size in bits 3-5 and 0-2, 8 << n; texture control word: bit 31
          mipmapped, bit 30 VQ, bits 27-29 pixel format), bounding sphere, u32 texture id
          (0xFFFFFFFF: none), 10 floats of material (3-5: the colour of an untextured mesh),
          u32 size of the strips that follow
  strip:  u32 flags (0x80: the mesh's last; 0x08: a triangle list, count = triangles),
          u32 count, then entries: a vertex (8 floats: position, normal, u, v), or a reuse of
          an earlier vertex (u32 0x5F << 24 | index delta * 32, s32 byte offset from the
          entry's end back to that vertex)
  The model scan finds meshes by their header and checks that the strips add up exactly.

texDC0.bin: the textures, headerless, in texture-id order, each in its Dreamcast layout
  (twiddled; VQ = 2 KB codebook of 2x2 blocks + twiddled indices; mipmaps smallest first,
  the full-size level last) and padded to 32 bytes. Sizes come from the meshes' TSP/TCW
  words; three textures don't match their meshes (FIXES), found by checking each mipmapped
  texture's half-size level against its top level; with them the layout ends exactly at the
  file's end.

The cars: Crazy Taxi.exe holds a record per car with the body model, its four wheel models
and the wheel positions (polDC0 is loaded at 0x0C390000 there), and a name: CZ_CADI,
CZ_IMPALA, CK_MUST, CZ_MERCURY, in the game's driver order (Axel, B.D. Joe, Gena, Gus).
Right and left wheels are separate models. The tail lights are separate models too (LIGHTS:
normal and braking); so are the shadows (not exported). The Cadillac has Axel at the wheel
(DRIVERS). Model units: about 1 = 6 inches;
y up, the car's front towards +z.
"""
import math
import os
import struct
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.environ.get("CRAZY_TAXI_DIR", "E:/SteamLibrary/steamapps/common/Crazy Taxi")
OUT = os.path.join(ROOT, "out", "ct_models")

# name -> (body model, [(wheel model, position)]: front right, front left, rear right, rear left)
CARS = {
    "cadillac": (2, [(3, (6.9, 2.84, 15.5)), (4, (-6.9, 2.84, 15.5)),
                     (5, (6.5, 2.84, -15.5)), (6, (-6.5, 2.84, -15.5))]),
    "impala": (24, [(3, (6.9, 2.84, 15.25)), (4, (-6.9, 2.84, 15.25)),
                    (5, (6.5, 2.84, -15.25)), (6, (-6.5, 2.84, -15.25))]),
    "mustang": (44, [(45, (6.9, 2.84, 14.6)), (46, (-6.9, 2.84, 14.6)),
                     (47, (6.9, 2.84, -14.6)), (48, (-6.9, 2.84, -14.6))]),
    "mercury": (30, [(31, (7.1, 2.84, 14.5)), (32, (-7.1, 2.84, 14.5)),
                     (33, (7.1, 2.84, -14.5)), (34, (-7.1, 2.84, -14.5))]),
}

# Traffic. The exe has a record per traffic car (0x19AEF0 on, 0xA8 bytes apart; pointers into
# polDC0 as above): +0x10 the body (then a simpler body and a coloured box for the distance),
# +0x2C-0x64 light pieces in three levels of detail (already in car space), +0x68 the wheel
# pair (one model, an axle with both wheels), mounted at the front axle (+0x84 y, +0x88 z) and
# the rear one (+0x90, +0x94). The bodies' textures are "decal alpha" (the TSP shading
# instruction, bits 6-7 = 2): the texture blends over the polygon's own colour by its alpha,
# and that colour is the paint, picked by the game per car, so the files have none (rendered
# without it the cars come out black). render() takes it as `paint`. The generic F-Zero cars
# become the sedan (record 0x19B0E8): body 184, tail lights 186/187, wheels 190.
TRAFFIC = {
    "sedan": dict(body=184, lights=(186, 187), wheel=190, axles=((3.2, 14.9), (3.2, -14.9))),
}
PAINT = (1.0, 0.0, 1.0)         # the traffic turntables' paint: a marker, lit, for taxi_gfx


# Tail lights (from the record after the cars' in the exe), already placed in car space:
# name -> (normal, braking). The Mercury's are its rear light pods with the lenses.
LIGHTS = {"cadillac": (14, 15), "impala": (28, 29), "mustang": (56, 57), "mercury": (42, 43)}

# The drivers. Characters are separate body parts, each at its own joint pointing along +x
# (heads along +y); the skeleton isn't in the data files, so the seated pose is built here by
# hand: hips on the seat, torso leaning back a little, arms reaching the steering wheel (a
# two-bone reach from shoulder to rim). Axel (green hair) is models 1112-1180: 1127 head with
# 1128-1130 (hair, headband), 1145 chest and 1146 open shirt, 1136/1143 sleeves, 1135/1142
# forearms, 1132/1139 hands (fists); his legs are under the dashboard and left out. The
# exe lists each driver's parts (at 0xFB39D0, after a grey stand-in: head, then per arm hand,
# forearm, upper arm, then chest and legs; the models between them are extras such as hair
# or glasses): B.D. Joe is 1181-1207 (cap, sunglasses, earrings), Gena 285-334 (red hair, a
# ponytail down her back, leopard top) and Gus 1235-1259. Each is seated against his car's
# steering wheel (the body mesh STEERING names; all four sit at x = 4.35), the hips 2.75 below
# and 5 behind its centre, the hands 0.85 above it; an arm entry's items may be tuples, all
# drawn in that bone's place (Joe's and Gus's cuffs, Gus's bracelet).
STEERING = {"cadillac": 33, "impala": 33, "mustang": 28, "mercury": 26}
_POSE = dict(lean=(0, 1, -0.18), chest=(0, 0, -1), neck=0.1, shoulder_drop=0.4, shoulder_w=1.7,
             grip=1.5, sprite_scale=1.2)


def _seat(y, z):
    """Hips and hands for a steering wheel centred at (4.35, y, z)."""
    return dict(hip=(4.35, y - 2.75, z - 5.0), wheel=(4.35, y + 0.85, z - 0.2))


DRIVERS = {
    "cadillac": dict(_POSE, name="Axel", torso=(1145, 1146), head=(1127, 1128, 1129, 1130),
                     arms=((1136, 1135, 1132), (1143, 1142, 1139)), torso_len=4.6,
                     upper_len=2.0, fore_len=2.5, hand_len=1.1, **_seat(7.75, 2.8)),
    "impala": dict(_POSE, name="B.D. Joe", torso=(1199,), head=(1181, 1182, 1183, 1184),
                   arms=((1190, (1189, 1191), 1186), (1197, (1196, 1198), 1194)), torso_len=4.6,
                   upper_len=1.8, fore_len=2.6, hand_len=1.1, **_seat(7.75, 3.68)),
    "mustang": dict(_POSE, name="Gena", torso=(296, 297), head=(285, 286, 287),
                    arms=((290, 333, 328), (291, 334, 332)), torso_len=4.5,
                    upper_len=2.3, fore_len=2.4, hand_len=1.0, **_seat(7.75, 2.14)),
    "mercury": dict(_POSE, name="Gus", torso=(1252,), head=(1235, 1236),
                    arms=((1243, (1241, 1242, 1244), 1238), (1250, (1249, 1251), 1247)),
                    torso_len=4.8, upper_len=2.0, fore_len=2.4, hand_len=1.2,
                    **_seat(8.96, 4.55)),
}

# Bie-Bar, the unlockable pink Cadillac: Axel's Cadillac with Gena at the wheel (her parts,
# seated at the Cadillac's wheel), its yellow paint turned pink and her red hair blonde. The
# changes are to the textures, made while it's drawn (Set.look): every yellow pixel of the
# body's textures, and every red one of Gena's head texture but for her lips (a box in it).
LOOKS = {"biebar": dict(car="cadillac", paint=(127, 130, 133), paint_hue=0.925, paint_sat=0.85,
                        hair=270, lips=(50, 4, 80, 22),
                        blonde=((250, 214, 118), (255, 250, 200)),
                        marker=(0.0, 0.0, 1.0))}     # its lenses' marker: blue (its paint is pink)
DRIVERS["biebar"] = dict(DRIVERS["mustang"], **_seat(7.75, 2.8))


def _base(name):
    """The model a car is drawn from (LOOKS: another car's, recoloured)."""
    return LOOKS[name]["car"] if name in LOOKS else name


def _recolour(img, look, tex):
    """A texture as LOOKS[look] has it: yellow paint -> pink, red hair -> blonde."""
    import colorsys
    L = LOOKS[look]
    a = np.asarray(img.convert("RGBA")).astype(np.float32) / 255
    rgb = a[..., :3]
    mx, mn = rgb.max(-1), rgb.min(-1)
    v = mx
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    hsv = np.vectorize(lambda r, g, b: colorsys.rgb_to_hsv(r, g, b)[0])
    hue = hsv(rgb[..., 0], rgb[..., 1], rgb[..., 2])
    out = rgb.copy()
    if tex in L["paint"]:
        m = (hue > 0.08) & (hue < 0.2) & (sat > 0.35) & (v > 0.2)
        to = np.vectorize(lambda s_, v_: colorsys.hsv_to_rgb(L["paint_hue"], s_, v_), otypes=[object])
        for y, x in zip(*np.nonzero(m)):
            out[y, x] = colorsys.hsv_to_rgb(L["paint_hue"], sat[y, x] * L["paint_sat"], min(1.0, v[y, x] * 1.05))
    if tex == L["hair"]:
        m = ((hue > 0.9) | (hue < 0.05)) & (sat > 0.45)
        x0, y0, x1, y1 = L["lips"]
        m[y0:y1, x0:x1] = False
        dark, light = (np.array(c, np.float32) / 255 for c in L["blonde"])
        lo, hi = np.percentile(v[m], 5), np.percentile(v[m], 98)
        t = np.clip((v - lo) / max(hi - lo, 1e-3), 0, 1)[..., None]
        out = np.where(m[..., None], dark + (light - dark) * t, out)
    a = np.concatenate([out, a[..., 3:]], -1)
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


# Cars from outside Crazy Taxi, as OBJ files (in a zip, as downloaded, read without unpacking):
# Dinitial is an AE86 Trueno (the project's toyota-corolla-ae86-super-drift-3d folder), one
# texture. Its units are about a centimetre, y up; `scale` brings it to about the taxis' size
# (sprites are sized to the car anyway: taxi_gfx.scale), `yaw` turns its nose to +z, and it's
# set on the ground (y = 0 at its lowest point); flip_normals: the file's point inward.
OBJ_CARS = {"dinitial": dict(
    zip=os.path.join(ROOT, "toyota-corolla-ae86-super-drift-3d", "source", "Hachiroku (AE86).zip"),
    obj="Hachiroku (AE86)/AE86Model.obj", tex="Hachiroku (AE86)/ae86_tex.jpg.jpg",
    scale=0.085, yaw=180, flip_normals=True,    # (its normals point inward)
    lenses=(0, 400, 290, 440), marker=(0.0, 0.0, 1.0))}
# lenses: the box in the texture with the tail lights' red, which becomes `marker` (blue: the
# car is white, so taxi_gfx can find it as it finds the taxis' magenta) for the game's pulse


class ObjMesh:
    """An OBJ object as render() takes a mesh: triangles of (x, y, z, nx, ny, nz, u, v)."""
    def __init__(self, tris, tex):
        self.tris, self.tex = tris, tex
        self.pvr = [0, 0, 0, 0]
        self.mat = (0.0,) * 10
        self.translucent = False

    def triangles(self):
        return self.tris


def read_obj(name):
    """-> [ObjMesh] for OBJ_CARS[name], placed as described there."""
    import zipfile
    C = OBJ_CARS[name]
    with zipfile.ZipFile(C["zip"]) as z:
        lines = z.read(C["obj"]).decode("utf-8", "replace").splitlines()
    vs, vts, vns, objs = [], [], [], {}
    cur = None
    for ln in lines:
        p = ln.split()
        if not p:
            continue
        if p[0] == "v":
            vs.append([float(x) for x in p[1:4]])
        elif p[0] == "vt":
            vts.append([float(x) for x in p[1:3]])
        elif p[0] == "vn":
            vns.append([float(x) for x in p[1:4]])
        elif p[0] == "o":
            cur = objs.setdefault(p[1], [])
        elif p[0] == "f":
            idx = [[int(k) if k else 0 for k in (c.split("/") + ["", ""])[:3]] for c in p[1:]]
            for k in range(1, len(idx) - 1):          # a fan for polygons
                cur.append((idx[0], idx[k], idx[k + 1]))
    V = np.array(vs) * C["scale"]
    a = math.radians(C["yaw"])
    R = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    V = V @ R.T
    V[:, 1] -= V[:, 1].min()
    N = np.array(vns) @ R.T if vns else None
    if N is not None and C.get("flip_normals"):
        N = -N
    out = []
    for faces in objs.values():
        tris = []
        for f in faces:
            pts = [V[i - 1] for i, _, _ in f]
            fn = np.cross(pts[1] - pts[0], pts[2] - pts[0])
            tri = []
            for (vi, ti, ni), pt in zip(f, pts):
                n = N[ni - 1] if ni else fn
                u, v = vts[ti - 1] if ti else (0.0, 0.0)
                tri.append(tuple(pt) + tuple(n) + (u, 1.0 - v))
            if fn.any():
                vn = sum(np.array(t[3:6]) for t in tri)
                if fn @ vn < 0:
                    tri = [tri[0], tri[2], tri[1]]
                tris.append(tuple(tri))
        out.append(ObjMesh(tris, "obj:" + name))
    return out


# The bike taxi: a tricycle pedicab (the rider in front, a wooden passenger box behind), with
# its own record in the exe (0xFE6FAC: wheels 17, 17, 18, 18, the frame 16, two shadows) that
# doesn't say where the parts go; measured from the frame: the front wheel (17, radius 3.6)
# under the fork, the rear pair (18, one model, x +-9.5) under the box's axle housing, the
# cranks (19, arms 2.41 along its y, the +x arm up) on the chainring, turned level.
BIKE = dict(frame=16, front=(17, (0, 3.6, 13.5)), rear=(18, (0, 3.6, -15.1)),
            crank=(19, (0, 3.5, 3.27), math.pi / 2), crank_r=2.41, pedal_x=1.5)
# Axel riding it: hips on the saddle (top y 9.34 around z 1.2), hands on the grips (x +-3.7,
# y 11.8, z 8.8), feet on the pedals. Leg parts: hips 1153 (shorts), thighs 1149/1152, shins
# 1148/1151, shoes 1147/1150 (the exe's part list after his chest), each along +x from its
# joint like the arms; the legs reach the pedals as the arms reach the wheel.
RIDER = dict(_POSE, torso=(1145, 1146), pelvis=(1153,), head=(1127, 1128, 1129, 1130),
             arms=((1136, 1135, 1132), (1143, 1142, 1139)),
             legs=((1149, 1148, 1147), (1152, 1151, 1150)),
             torso_len=4.6, upper_len=2.0, fore_len=2.5, hand_len=1.1, hip=(0, 10.0, 0.6),
             lean=(0, 1, 0.55), grip_x=3.3, grip_yz=(11.8, 8.8), hip_w=1.0, thigh_len=4.0,
             shin_len=4.4, shoulder_w=1.7)

# Textures stored differently from what their meshes say: id -> (w, h, texture control byte).
# 74 isn't used by any model; 119 and 156 are stored without mipmaps.
FIXES = {0: {74: (64, 64, 0xCC), 119: (32, 32, 0x00), 156: (128, 128, 0x54)}}


# ------------------------------------------------------------------ models

def _u(d, o):
    return struct.unpack_from("<I", d, o)[0]


def _entries(sf, cnt):
    return cnt * 3 if sf & 8 else cnt


def _mesh_end(d, o):
    """The end of the mesh starting at o, or None if there's no valid mesh there."""
    if o + 0x50 > len(d) or not _u(d, o) & 0x80000000 or _u(d, o + 4) >> 24 != 0x83:
        return None
    size = _u(d, o + 0x4C)
    p, end = o + 0x50, o + 0x50 + size
    if size == 0 or end > len(d):
        return None
    while p < end:
        sf, cnt = _u(d, p), _u(d, p + 4)
        if cnt == 0 or cnt > 4096 or sf > 0xFF:
            return None
        p += 8
        for _ in range(_entries(sf, cnt)):
            if p >= end:
                return None
            p += 8 if _u(d, p) >> 24 == 0x5F else 32
    return end if p == end else None


class Mesh:
    def __init__(self, d, o, verts_at):
        self.pvr = [_u(d, o + 4 * k) for k in range(4)]
        self.tex = _u(d, o + 0x20)
        self.mat = struct.unpack_from("<10f", d, o + 0x24)
        self.end = o + 0x50 + _u(d, o + 0x4C)
        self.strips = []
        p = o + 0x50
        while p < self.end:
            sf, cnt = _u(d, p), _u(d, p + 4)
            p += 8
            s = []
            for _ in range(_entries(sf, cnt)):
                if _u(d, p) >> 24 == 0x5F:
                    v = verts_at[p + 8 + struct.unpack_from("<i", d, p + 4)[0]]
                    step = 8
                else:
                    v = struct.unpack_from("<8f", d, p)
                    step = 32
                verts_at[p] = v
                s.append(v)
                p += step
            self.strips.append((sf, s))

    @property
    def translucent(self):
        return (self.pvr[0] >> 24) & 7 in (2, 4)

    def triangles(self):
        """-> list of 3 vertices each, wound to face along their vertex normals."""
        out = []
        for sf, s in self.strips:
            tris = (list(zip(s[0::3], s[1::3], s[2::3])) if sf & 8 else
                    [(s[i], s[i + 1], s[i + 2]) for i in range(len(s) - 2)])
            for a, b, c in tris:
                pa, pb, pc = (np.array(v[:3]) for v in (a, b, c))
                n = np.cross(pb - pa, pc - pa)
                if not n.any():
                    continue
                vn = np.array(a[3:6]) + np.array(b[3:6]) + np.array(c[3:6])
                out.append((a, b, c) if n @ vn >= 0 else (a, c, b))
        return out


def read_models(d):
    """-> list of models, each a list of Meshes."""
    models, verts_at, o = [], {}, 0
    while o < len(d) - 0x50:
        if _mesh_end(d, o) is None:
            o += 4
            continue
        meshes = []
        while _mesh_end(d, o):
            meshes.append(Mesh(d, o, verts_at))
            o = meshes[-1].end
        models.append(meshes)
    return models


# ------------------------------------------------------------------ textures

def _spread(n):
    return sum(((n >> b) & 1) << (2 * b) for b in range(16))


_tw = {}


def _twiddled(w, h):
    """(h, w) indices into twiddled data: Morton squares of the short side, along the long."""
    if (w, h) not in _tw:
        s = min(w, h)
        sp = np.array([_spread(i) for i in range(max(w, h))], np.int64)
        y, x = np.mgrid[0:h, 0:w]
        blk = (x // s) if w > h else (y // s)
        _tw[w, h] = blk * s * s + ((sp[x % s] << 1) | sp[y % s])
    return _tw[w, h]


def _rgba(px, fmt):
    px = px.astype(np.uint32)
    if fmt == 0:                                                    # ARGB1555
        a = np.where(px & 0x8000, 255, 0)
        r, g, b = (px >> 10 & 31) * 255 // 31, (px >> 5 & 31) * 255 // 31, (px & 31) * 255 // 31
    elif fmt == 1:                                                  # RGB565
        a = np.full_like(px, 255)
        r, g, b = (px >> 11 & 31) * 255 // 31, (px >> 5 & 63) * 255 // 63, (px & 31) * 255 // 31
    elif fmt == 2:                                                  # ARGB4444
        a, r, g, b = (px >> 12 & 15) * 17, (px >> 8 & 15) * 17, (px >> 4 & 15) * 17, (px & 15) * 17
    else:
        raise ValueError(f"pixel format {fmt}")
    return np.stack([r, g, b, a], -1).astype(np.uint8)


def _vq_mips(w):
    return 1 + sum((s // 2) ** 2 for s in (2 << k for k in range(12)) if s < w)


def _mips(w):
    return 6 + 2 * sum(s * s for s in (1 << k for k in range(12)) if s < w)


def tex_size(w, h, tc):
    if tc & 0x40:
        return 2048 + (_vq_mips(w) if tc & 0x80 else 0) + w * h // 4
    return (_mips(w) if tc & 0x80 else 0) + w * h * 2


def decode(data, off, w, h, tc):
    """A texture's full-size level as an RGBA image (rows as stored: v = 0 at the top)."""
    fmt = (tc >> 3) & 7
    if tc & 0x40:
        book = np.frombuffer(data, "<u2", 1024, off).reshape(256, 4)
        p = off + 2048 + (_vq_mips(w) if tc & 0x80 else 0)
        e = book[np.frombuffer(data, np.uint8, w * h // 4, p)[_twiddled(w // 2, h // 2)]]
        px = np.zeros((h, w), np.uint16)
        px[0::2, 0::2], px[1::2, 0::2] = e[..., 0], e[..., 1]
        px[0::2, 1::2], px[1::2, 1::2] = e[..., 2], e[..., 3]
    else:
        p = off + (_mips(w) if tc & 0x80 else 0)
        px = np.frombuffer(data, "<u2", w * h, p)[_twiddled(w, h)]
    return Image.fromarray(_rgba(px, fmt))


def texture_table(models, data_len, fixes=None):
    """texture id -> (offset, w, h, texture control byte)."""
    info = {}
    for meshes in models:
        for me in meshes:
            if me.tex != 0xFFFFFFFF:
                info.setdefault(me.tex, (8 << ((me.pvr[2] >> 3) & 7), 8 << (me.pvr[2] & 7), me.pvr[3] >> 24))
    info.update(fixes or {})
    tab, o = {}, 0
    for i in range(max(info) + 1):
        if i not in info:
            raise ValueError(f"texture {i}: no size known")
        tab[i] = (o,) + info[i]
        o += -(-tex_size(*info[i]) // 32) * 32
    if o != data_len:
        raise ValueError(f"textures end at {o}, the file at {data_len}")
    return tab


class Set:
    """One polDC/texDC pair."""
    def __init__(self, n=0):
        base = os.path.join(GAME, "data_little")
        self.models = read_models(open(os.path.join(base, f"polDC{n}.bin"), "rb").read())
        self.tex_data = open(os.path.join(base, f"texDC{n}.bin"), "rb").read()
        self.tex_tab = texture_table(self.models, len(self.tex_data), FIXES.get(n))
        self._tex = {}
        self.look = None            # a LOOKS name: its textures recoloured

    def texture(self, i):
        if isinstance(i, str) and i.startswith("obj:"):         # an OBJ car's (OBJ_CARS)
            if i not in self._tex:
                import io
                import zipfile
                C = OBJ_CARS[i[4:]]
                with zipfile.ZipFile(C["zip"]) as z:
                    img = Image.open(io.BytesIO(z.read(C["tex"]))).convert("RGBA")
                if C.get("lenses"):                 # the tail lights' red -> the marker
                    a = np.asarray(img).copy()
                    x0, y0, x1, y1 = C["lenses"]
                    box = a[y0:y1, x0:x1].astype(int)
                    r, g, b = box[..., 0], box[..., 1], box[..., 2]
                    red = (r > 140) & (r > 1.8 * g) & (r > 1.8 * b)
                    box[red, :3] = [int(255 * v) for v in C["marker"]]
                    a[y0:y1, x0:x1] = box
                    img = Image.fromarray(a.astype(np.uint8), "RGBA")
                self._tex[i] = img
            return self._tex[i]
        key = (self.look, i) if self.look in LOOKS else i
        if key not in self._tex:
            if key != i:
                L = LOOKS[self.look]
                img = self.texture_plain(i)
                self._tex[key] = (_recolour(img, self.look, i) if i in L["paint"] or i == L["hair"]
                                  else img)
            else:
                self._tex[i] = decode(self.tex_data, *self.tex_tab[i])
        return self._tex[key]

    def texture_plain(self, i):
        if i not in self._tex:
            self._tex[i] = decode(self.tex_data, *self.tex_tab[i])
        return self._tex[i]

    def car(self, name, braking=False):
        """-> list of (mesh, offset or transform) for the body, tail lights, driver (where
        DRIVERS has one) and wheels."""
        body, wheels = CARS[_base(name)]
        out = [(me, (0, 0, 0)) for me in self.models[body] + self.models[LIGHTS[_base(name)][braking]]]
        out += self.driver(name)
        for w, pos in wheels:
            out += [(me, pos) for me in self.models[w]]
        return out


    def traffic(self, name):
        """-> list of (mesh, offset) for a traffic car: body, tail lights and wheels."""
        T = TRAFFIC[name]
        out = [(me, (0, 0, 0)) for m in (T["body"],) + T["lights"] for me in self.models[m]]
        for y, z in T["axles"]:
            out += [(me, (0, y, z)) for me in self.models[T["wheel"]]]
        return out

    def bike(self, rider="seat"):
        """-> list of (mesh, offset or transform[, flat colour]) for the bike taxi; rider:
        "seat" (Axel on it), "none", or "flat" (him in DRIVER_MARKER, unlit)."""
        B = BIKE
        out = [(me, (0, 0, 0)) for me in self.models[B["frame"]]]
        for m, pos in (B["front"], B["rear"]):
            out += [(me, pos) for me in self.models[m]]
        m, pos, angle = B["crank"]
        R = _rot_x(angle)
        R[:3, 3] = pos
        out += [(me, R) for me in self.models[m]]
        if rider != "none":
            pedals = ((R @ np.array([B["pedal_x"], B["crank_r"], 0, 1]))[:3],
                      (R @ np.array([-B["pedal_x"], -B["crank_r"], 0, 1]))[:3])
            for model, X in _rider_pose(RIDER, pedals):
                out += [(me, X, DRIVER_MARKER) if rider == "flat" else (me, X) for me in self.models[model]]
        return out

    def driver(self, name, centred=False, sprite=False):
        """-> list of (mesh, 4x4 transform) for the car's driver, seated (none if unknown).
        sprite: enlarged by sprite_scale about the hips (for the F-Zero sprites, where he'd
        otherwise be a couple of pixels); centred: moved over to the car's centre line."""
        P = DRIVERS.get(name)
        if not P:
            return []
        shift = np.eye(4)
        hip = np.asarray(P["hip"], float)
        if sprite:
            k = P.get("sprite_scale", 1.0)
            shift[:3, :3] *= k
            shift[:3, 3] = hip - k * hip
        if centred:
            shift[0, 3] -= hip[0]
        out = []
        for model, X in _driver_pose(P):
            out += [(me, shift @ X) for me in self.models[model]]
        return out

    def lenses(self, name, braking=False):
        """The tail lights' red lenses (meshes of the light model with a mostly red texture)."""
        out = []
        for me in self.models[LIGHTS[_base(name)][braking]]:
            if me.tex != 0xFFFFFFFF:
                r, g, b = np.asarray(self.texture(me.tex)).reshape(-1, 4)[:, :3].mean(0)
                if r > 1.5 * g and r > 1.5 * b:
                    out.append(me)
        return out


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def _frame(origin, x, up, y=None):
    """4x4 transform: local x along `x`, local y towards `up`, local z = x cross y."""
    x = _unit(x)
    z = _unit(np.cross(x, up))
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(z, x), z, origin
    return m


def _rot_x(a):
    m = np.eye(4)
    ca, sa = math.cos(a), math.sin(a)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = ca, -sa, sa, ca
    return m


def _two_bone(root, target, a, b, pole):
    """The middle joint of a two-bone reach from root towards target, bent towards pole."""
    d = target - root
    L = min(np.linalg.norm(d), a + b - 1e-3)
    f = _unit(d)
    pole = _unit(pole - (pole @ f) * f)
    ca = (a * a + L * L - b * b) / (2 * a * L)
    return root + a * (ca * f + math.sqrt(max(0.0, 1 - ca * ca)) * pole)


def _rider_pose(P, pedals):
    """-> [(model, transform)] for Axel on the bike (see RIDER): leaning to the grips, his
    head up to look ahead, knees forward over the pedals."""
    up = _unit(P["lean"])
    hip = np.asarray(P["hip"], float)
    top = hip + P["torso_len"] * up
    fwd = np.array([0, 0, 1.0])
    parts = [(m, _frame(hip, up, P["chest"])) for m in P["torso"]]
    parts += [(m, _frame(hip - 0.3 * up, up, P["chest"])) for m in P["pelvis"]]
    hup = _unit(np.array([0, 1.0, 0.25]))
    face = _unit(fwd - (fwd @ hup) * hup)
    H = np.eye(4)
    H[:3, 0], H[:3, 1], H[:3, 2], H[:3, 3] = face, hup, np.cross(face, hup), top + P["neck"] * up
    parts += [(m, H) for m in P["head"]]
    side = _unit(np.cross(up, P["chest"]))
    a, b = P["upper_len"], P["fore_len"] + P["hand_len"]
    for sgn, (sleeve, fore, hand) in zip((1, -1), P["arms"]):
        sh = top - P["shoulder_drop"] * up + sgn * P["shoulder_w"] * side
        grip = np.array([sgn * P["grip_x"] * np.sign(side[0] or 1), *P["grip_yz"]])
        elbow = _two_bone(sh, grip, a, b, sgn * 0.8 * side + np.array([0.0, -1.0, 0.0]))
        wrist = elbow + P["fore_len"] * _unit(grip - elbow)
        for bone, X in ((sleeve, _frame(sh, elbow - sh, up)), (fore, _frame(elbow, grip - elbow, up)),
                        (hand, _frame(wrist, grip - elbow, up))):
            parts += [(m, X) for m in (bone if isinstance(bone, tuple) else (bone,))]
    for sgn, (thigh, shin, shoe), pedal in zip((1, -1), P["legs"], pedals):
        hj = hip + sgn * P["hip_w"] * side - 0.4 * up
        knee = _two_bone(hj, pedal, P["thigh_len"], P["shin_len"], np.array([sgn * 0.25, 0.3, 1.0]))
        ankle = knee + P["shin_len"] * _unit(pedal - knee)
        parts += [(thigh, _frame(hj, knee - hj, fwd)), (shin, _frame(knee, ankle - knee, fwd)),
                  (shoe, _frame(ankle, np.array([0, -1.0, 0.0]), fwd))]
    return parts


def _driver_pose(P):
    """-> [(model, transform)] for a seated driver (see DRIVERS)."""
    up = _unit(P["lean"])
    hip = np.asarray(P["hip"], float)
    top = hip + P["torso_len"] * up
    parts = [(m, _frame(hip, up, P["chest"])) for m in P["torso"]]
    face = -_unit(P["chest"])                                   # the chest faces local -y
    face = _unit(face - (face @ up) * up)
    H = np.eye(4)
    H[:3, 0], H[:3, 1], H[:3, 2], H[:3, 3] = face, up, np.cross(face, up), top + P["neck"] * up
    parts += [(m, H) for m in P["head"]]
    side = _unit(np.cross(up, P["chest"]))
    a, b = P["upper_len"], P["fore_len"] + P["hand_len"]
    for sgn, (sleeve, fore, hand) in zip((1, -1), P["arms"]):
        sh = top - P["shoulder_drop"] * up + sgn * P["shoulder_w"] * side
        grip = np.asarray(P["wheel"], float) + sgn * P["grip"] * side
        d = grip - sh
        L = min(np.linalg.norm(d), a + b - 1e-3)
        f = _unit(d)
        pole = sgn * 0.6 * side + np.array([0.0, -1.0, 0.0])        # elbows down and out
        pole = _unit(pole - (pole @ f) * f)
        ca = (a * a + L * L - b * b) / (2 * a * L)
        elbow = sh + a * (ca * f + math.sqrt(max(0.0, 1 - ca * ca)) * pole)
        wrist = elbow + P["fore_len"] * _unit(grip - elbow)
        for bone, X in ((sleeve, _frame(sh, elbow - sh, up)), (fore, _frame(elbow, grip - elbow, up)),
                        (hand, _frame(wrist, grip - elbow, up))):
            parts += [(m, X) for m in (bone if isinstance(bone, tuple) else (bone,))]
    return parts


def place(v, off):
    """A vertex (8 floats) moved by `off`: a translation (x, y, z) or a 4x4 transform.
    -> (position, normal) as arrays."""
    pos, nrm = np.array(v[:3], float), np.array(v[3:6], float)
    if np.ndim(off) == 2:
        return off[:3, :3] @ pos + off[:3, 3], off[:3, :3] @ nrm
    return pos + off, nrm


# ------------------------------------------------------------------ OBJ

def export_obj(s, name, folder, braking=False):
    os.makedirs(folder, exist_ok=True)
    stem = name + ("_braking" if braking else "")
    obj, mtl, used = [f"mtllib {stem}.mtl"], [], {}
    nv = 0
    for k, (me, off) in enumerate(s.car(name, braking)):
        key = me.tex if me.tex != 0xFFFFFFFF else ("rgb",) + tuple(round(c, 3) for c in me.mat[3:6])
        if key not in used:
            m = f"m{len(used)}"
            used[key] = m
            mtl.append(f"newmtl {m}")
            if me.tex != 0xFFFFFFFF:
                png = f"tex_{me.tex:03d}.png"
                s.texture(me.tex).save(os.path.join(folder, png))
                mtl += ["Kd 1 1 1", f"map_Kd {png}"]
                if me.translucent:
                    mtl.append(f"map_d {png}")
            else:
                mtl.append("Kd %.3f %.3f %.3f" % tuple(me.mat[3:6]))
            mtl.append("")
        obj += [f"o part{k}", f"usemtl {used[key]}"]
        for tri in me.triangles():
            for v in tri:
                (x, y, z), (nx, ny, nz) = place(v, off)
                obj += [f"v {x:.4f} {y:.4f} {z:.4f}", f"vn {nx:.4f} {ny:.4f} {nz:.4f}",
                        f"vt {v[6]:.4f} {1 - v[7]:.4f}"]
            obj.append("f " + " ".join(f"{nv + j}/{nv + j}/{nv + j}" for j in (1, 2, 3)))
            nv += 3
    open(os.path.join(folder, name + ".obj"), "w").write("\n".join(obj) + "\n")
    open(os.path.join(folder, name + ".mtl"), "w").write("\n".join(mtl))
    return nv // 3


# ------------------------------------------------------------------ preview renderer

def _wrap(x, flip, clamp):
    """A texture coordinate as the PowerVR samples it (TSP word: bits 18/17 flip U/V, bits
    16/15 clamp U/V): clamped to the texture, mirrored on every other repeat, or repeated.
    The traffic sedan's body texture is mirrored (its U runs 0.5-2.5), and taking it as a
    plain repeat drew one half of the car with the texture shifted instead of mirrored."""
    if clamp:
        return np.clip(x, 0.0, 1.0 - 1e-6)
    if flip:
        x = np.mod(x, 2.0)
        return np.where(x >= 1.0, 2.0 - x - 1e-6, x)
    return np.mod(x, 1.0)


def render(s, parts, yaw=200, pitch=15, size=256, scale=None, centre=(0, 8, -3),
           light=(0.3, 0.8, -0.5), ambient=0.55, ss=2, dist=None, view_light=False, paint=None):
    """Z-buffered, textured. parts: list of (mesh, offset). yaw 0 looks at the front, 180 at
    the back, 90 at the left side; pitch looks down. dist: the camera's distance from `centre`
    for perspective (None: orthographic). view_light: `light` is relative to the camera
    (x right, y up, z towards the viewer) rather than the car. paint: the colour under
    decal-alpha textures (the traffic cars' paint). Returns an RGBA image (transparent
    background)."""
    y, p = math.radians(yaw), math.radians(pitch)
    R = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    P = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    M = P @ R
    L = np.array(light, float); L /= np.linalg.norm(L)
    if view_light:
        L = M.T @ L
    S = size * ss
    sc = (scale or size / 62) * ss
    col = np.zeros((S, S, 4), np.float32)
    zb = np.full((S, S), -1e9)
    for part in parts:
        me, off = part[:2]
        flat = part[2] if len(part) > 2 else None            # an unlit marker colour
        tx = (np.asarray(s.texture(me.tex)).astype(np.float32) / 255
              if me.tex != 0xFFFFFFFF and flat is None else None)
        for tri in me.triangles():
            v = np.array(tri, np.float64)
            for k in range(3):
                v[k, :3], v[k, 3:6] = place(tri[k], off)
            q = (v[:, :3] - centre) @ M.T
            f = dist / np.maximum(dist - q[:, 2], 1e-3) if dist else 1
            sx, sy = S / 2 + q[:, 0] * f * sc, S / 2 - q[:, 1] * f * sc
            x0, x1 = max(0, int(sx.min())), min(S - 1, int(math.ceil(sx.max())))
            y0, y1 = max(0, int(sy.min())), min(S - 1, int(math.ceil(sy.max())))
            den = (sy[1] - sy[2]) * (sx[0] - sx[2]) + (sx[2] - sx[1]) * (sy[0] - sy[2])
            if x0 > x1 or y0 > y1 or abs(den) < 1e-9:
                continue
            yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1] + 0.5
            w0 = ((sy[1] - sy[2]) * (xx - sx[2]) + (sx[2] - sx[1]) * (yy - sy[2])) / den
            w1 = ((sy[2] - sy[0]) * (xx - sx[2]) + (sx[0] - sx[2]) * (yy - sy[2])) / den
            w2 = 1 - w0 - w1
            z = w0 * q[0, 2] + w1 * q[1, 2] + w2 * q[2, 2]
            zs = zb[y0:y1 + 1, x0:x1 + 1]
            ok = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (z > zs)
            if not ok.any():
                continue
            n = w0[..., None] * v[0, 3:6] + w1[..., None] * v[1, 3:6] + w2[..., None] * v[2, 3:6]
            n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
            lit = ambient + (1 - ambient) * np.clip(n @ L, 0, 1)
            if tx is not None:
                th, tw = tx.shape[:2]
                u = w0 * v[0, 6] + w1 * v[1, 6] + w2 * v[2, 6]
                t = w0 * v[0, 7] + w1 * v[1, 7] + w2 * v[2, 7]
                tsp = me.pvr[2]
                u = _wrap(u, (tsp >> 18) & 1, (tsp >> 16) & 1)
                t = _wrap(t, (tsp >> 17) & 1, (tsp >> 15) & 1)
                c = tx[np.minimum(np.floor(t * th).astype(int), th - 1),
                       np.minimum(np.floor(u * tw).astype(int), tw - 1)].copy()
                if paint is not None and (me.pvr[2] >> 6) & 3 == 2:
                    a = c[..., 3:4]
                    c[..., :3] = c[..., :3] * a + np.asarray(paint, np.float32) * (1 - a)
                elif me.translucent:
                    ok &= c[..., 3] > 0.5
            else:
                c = np.zeros(z.shape + (4,), np.float32)
                c[..., :3] = me.mat[3:6] if flat is None else flat
            if flat is None:
                c[..., :3] *= lit[..., None]
            c[..., 3] = 1
            col[y0:y1 + 1, x0:x1 + 1][ok] = c[ok]
            zs[ok] = z[ok]
    im = Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8))
    return im.resize((size, size), Image.LANCZOS) if ss > 1 else im


# The turntable the F-Zero sprites are made from (tools/taxi_gfx.py): numbered like the old
# taxianimation.gif, frame 37 straight from behind and the nose turning LEFT as the number
# goes up (frames 38-62 are the race's left-turn views; the game mirrors them for right
# turns), 101 frames to the turn. The camera is low and close (perspective), about where
# F-Zero's race camera sits; the light is fixed to the camera, from above and in front. The
# tail lights' lenses are drawn in MARKER, unlit, so taxi_gfx can give them the palette entry
# the game pulses; the shadow isn't drawn. The driver is in his seat (drawn 1.2x size, see
# Set.driver), except in the extra frames after the turn (TT_EXTRA): 101 (straight behind)
# and 102 (straight ahead) with him on the centre line, because the game stores some views as
# one half and mirrors it (the rivals' straight-behind and straight-ahead views, the jump
# view, the lives icon), where a driver in the left seat would show twice; 103-107 the race
# poses' frames without him; 108-116 the race poses' frames and their right-turn mirror
# angles with him drawn flat in DRIVER_MARKER, to find where he shows. In the race he's a
# sprite of his own (taxi_gfx.py), so the car's hardware-mirrored right turns don't move
# him to the other seat.
TURNTABLE = os.path.join(ROOT, "cadillac_turntable.png")


def turntable_path(name):
    return os.path.join(ROOT, f"{name}_turntable.png")
TT_FRAMES, TT_REAR, TT_COLS = 101, 37, 10
TT_EXTRA = {101: (0, "centred"), 102: (180, "centred")}   # extra frame -> (angle, seat)
TT_NO_DRIVER = (37, 39, 40, 41, 45)                         # -> frames 103-107
TT_DRIVER_ONLY = (37, 39, 40, 41, 45, 35, 34, 33, 29)      # -> frames 108-116
for _k, _f in enumerate(TT_NO_DRIVER + TT_DRIVER_ONLY):
    TT_EXTRA[103 + _k] = ((_f - TT_REAR) * 360 / TT_FRAMES,
                          "none" if _k < len(TT_NO_DRIVER) else "flat")
DRIVER_MARKER = (0.0, 1.0, 0.0)
TT_W, TT_H, TT_SCALE = 384, 224, 4.5
TT_CAMERA = dict(pitch=10, dist=70, centre=(0, 7, -3), light=(0.2, 0.8, 0.6), ambient=0.5)
MARKER = (1.0, 0.0, 1.0)


def turntable_frame(s, name, f):
    s.look = name if name in LOOKS else None
    if name == "bike":         # the rider is part of the bike's pictures (on the centre line)
        angle, seat = TT_EXTRA.get(f, ((f - TT_REAR) * 360 / TT_FRAMES, "seat"))
        im = render(s, s.bike("flat" if seat == "flat" else "seat"), yaw=180 + angle, size=TT_W,
                    scale=TT_SCALE, view_light=True, **TT_CAMERA)
        top = (TT_W - TT_H) // 2
        return im.crop((0, top, TT_W, top + TT_H))
    if name in OBJ_CARS:       # no driver: every frame is the car alone
        angle = TT_EXTRA[f][0] if f in TT_EXTRA else (f - TT_REAR) * 360 / TT_FRAMES
        if not hasattr(s, "_obj"):
            s._obj = {}
        if name not in s._obj:
            s._obj[name] = [(me, (0, 0, 0)) for me in read_obj(name)]
        im = render(s, s._obj[name], yaw=180 + angle, size=TT_W, scale=TT_SCALE,
                    view_light=True, **TT_CAMERA)
        top = (TT_W - TT_H) // 2
        return im.crop((0, top, TT_W, top + TT_H))
    if name in TRAFFIC:
        angle = TT_EXTRA[f][0] if f in TT_EXTRA else (f - TT_REAR) * 360 / TT_FRAMES
        im = render(s, s.traffic(name), yaw=180 + angle, size=TT_W, scale=TT_SCALE,
                    view_light=True, paint=PAINT, **TT_CAMERA)
        top = (TT_W - TT_H) // 2
        return im.crop((0, top, TT_W, top + TT_H))
    lenses = set(map(id, s.lenses(name)))
    parts = [(me, off) for me, off in s.car(name)]
    parts = [p for p in parts if not any(p[0] is me for me, _ in s.driver(name))]
    angle, seat = TT_EXTRA.get(f, ((f - TT_REAR) * 360 / TT_FRAMES, "seat"))
    marker = LOOKS[name].get("marker", MARKER) if name in LOOKS else MARKER
    parts = [(me, off, marker) if id(me) in lenses else (me, off) for me, off in parts]
    if seat != "none":
        driver = s.driver(name, centred=seat == "centred", sprite=True)
        parts += [(me, X, DRIVER_MARKER) if seat == "flat" else (me, X) for me, X in driver]
    im = render(s, parts, yaw=180 + angle, size=TT_W, scale=TT_SCALE, view_light=True, **TT_CAMERA)
    top = (TT_W - TT_H) // 2
    return im.crop((0, top, TT_W, top + TT_H))


def turntable(s, name="cadillac", path=None):
    path = path or turntable_path(name)
    n = TT_FRAMES + len(TT_EXTRA)
    rows = -(-n // TT_COLS)
    sheet = Image.new("RGBA", (TT_COLS * TT_W, rows * TT_H))
    for f in range(n):
        im = turntable_frame(s, name, f)
        a = np.asarray(im)
        assert not (a[0, :, 3].any() or a[-1, :, 3].any() or a[:, 0, 3].any() or a[:, -1, 3].any()), f
        sheet.paste(im, ((f % TT_COLS) * TT_W, (f // TT_COLS) * TT_H))
    sheet.save(path)
    return path


def turntable_frames(path=TURNTABLE):
    """-> the turntable's frames as RGBA arrays."""
    sheet = np.asarray(Image.open(path).convert("RGBA"))
    return [sheet[(f // TT_COLS) * TT_H:(f // TT_COLS + 1) * TT_H, (f % TT_COLS) * TT_W:(f % TT_COLS + 1) * TT_W]
            for f in range(TT_FRAMES + len(TT_EXTRA))]


def preview(s):
    from PIL import ImageDraw
    views = [("rear", 180, 12), ("3/4 rear", 215, 15), ("side", 270, 8), ("3/4 front", 35, 20)]
    T = 300
    sheet = Image.new("RGBA", (len(views) * T, len(CARS) * T), (50, 50, 60, 255))
    dr = ImageDraw.Draw(sheet)
    for r, name in enumerate(CARS):
        for c, (label, yaw, pitch) in enumerate(views):
            sheet.alpha_composite(render(s, s.car(name), yaw, pitch, T), (c * T, r * T))
            dr.text((c * T + 4, r * T + 3), f"{name} ({CARS[name][0]}), {label}", fill=(255, 220, 0, 255))
    return sheet


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "export"
    s = Set(0)
    os.makedirs(OUT, exist_ok=True)
    if cmd == "export":
        for name in CARS:
            n = export_obj(s, name, os.path.join(OUT, name))
            export_obj(s, name, os.path.join(OUT, name), braking=True)
            print(f"{name}: {n} triangles -> {os.path.join(OUT, name, name + '.obj')} (and _braking)")
    elif cmd == "turntable":
        for name in (sys.argv[2:] or ["cadillac"]):
            print("wrote", turntable(s, name))
    elif cmd == "preview":
        path = os.path.join(OUT, "taxis.png")
        preview(s).save(path)
        print("wrote", path)
    else:
        sys.exit(__doc__)
