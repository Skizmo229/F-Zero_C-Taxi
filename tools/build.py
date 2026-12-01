"""Build "F-Zero C-Taxi": F-Zero (U) with Crazy Taxi's songs on five courses' music and a taxi for
the Blue Falcon (All I Want on Mute City: aiw_song.py; the other four: ct_songs.py).

    python tools/build.py            # -> out/F-Zero C-Taxi.sfc and out/F-Zero C-Taxi.ips

Reads the original ROM from "F-ZERO (U) [!].zip" in the project folder (never modified).

Music: F-Zero uploads its whole sound RAM image once at boot, from one stream of
[length, ARAM address, data] blocks at $01:8000 (the boot code at $00:F80B loads the bank).
The ROM has no room to grow that stream in place, so the ROM is expanded (to 1 MB then; 2 MB now, for the bike taxi) and the
stream is copied to $10:8000, and the boot code's bank byte is pointed there. The new songs'
bytes are written into the stream's own blocks where those cover the same sound RAM, and the
rest (what goes where the game uploads nothing) are appended as blocks. Everything else in the
stream is byte for byte the game's own. The course -> song table (ROM $03:9E68) is rewritten
so each league plays each song once (ct_songs.py).

Graphics: see taxi_gfx.py (the player's car, its lives icon and its car-select animation,
redrawn in place in the Blue Falcon's ROM bank $08, plus its palette).
"""
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import aiw_song  # noqa: E402
import ct_songs  # noqa: E402
import nspc_song  # noqa: E402

ZIP = os.path.join(ROOT, "F-ZERO (U) [!].zip")
OUT = os.path.join(ROOT, "out", "F-Zero C-Taxi.sfc")
ORIG_MD5 = "6f334790120e1fe1a972ff184d2cfc50"

STREAM = 0x8000                 # $01:8000
NEW_STREAM = 0x80000            # $10:8000
STREAM_END = 0x90000            # $12:8000 holds the sound test's code (sound_test.py)
BANK_BYTE = 0x780D              # $00:F80B LDA #$0100 -> high byte is the stream's bank


def u16(b, o):
    return b[o] | b[o + 1] << 8


def load_original():
    import hashlib
    with zipfile.ZipFile(ZIP) as z:
        name = next(n for n in z.namelist() if n.lower().endswith((".smc", ".sfc")))
        rom = z.read(name)
    rom = rom[len(rom) % 1024:]
    if hashlib.md5(rom).hexdigest() != ORIG_MD5:
        raise SystemExit("unexpected ROM (want F-ZERO (U) [!], md5 " + ORIG_MD5 + ")")
    return bytearray(rom)


def read_stream(rom, off):
    """-> ([(address, data)], jump address)"""
    blocks = []
    while True:
        n, dest = u16(rom, off), u16(rom, off + 2)
        if n == 0:
            return blocks, dest
        blocks.append((dest, bytes(rom[off + 4:off + 4 + n])))
        off += 4 + n


def write_stream(blocks, jump):
    out = bytearray()
    for dest, data in blocks:
        out += len(data).to_bytes(2, "little") + dest.to_bytes(2, "little") + data
    out += b"\0\0" + jump.to_bytes(2, "little")
    return out


def patch_blocks(blocks, new):
    """Write `new` [(address, bytes)] into the stream's own blocks where they cover the same
    sound RAM (so the stream doesn't carry the old bytes and the new ones both); the parts no
    block covers come back as extra blocks. -> (patched blocks, extra blocks)"""
    out = [(dest, bytearray(data)) for dest, data in blocks]
    extra = []
    for a, data in new:
        covered = bytearray(len(data))
        for dest, buf in out:
            lo, hi = max(a, dest), min(a + len(data), dest + len(buf))
            if lo < hi:
                buf[lo - dest:hi - dest] = data[lo - a:hi - a]
                covered[lo - a:hi - a] = b"\1" * (hi - lo)
        i = 0
        while i < len(data):
            if covered[i]:
                i += 1
                continue
            j = i
            while j < len(data) and not covered[j]:
                j += 1
            extra.append((a + i, bytes(data[i:j])))
            i = j
    return [(dest, bytes(buf)) for dest, buf in out], extra


# The internal name in the ROM's header (21 bytes at $00:FFC0, ASCII, space-padded): what
# emulators, flash carts and ROM managers show. The game's own is F-ZERO.
TITLE = "F-ZERO C-TAXI"


def set_title(rom):
    assert len(TITLE) <= 21 and TITLE.isascii()
    rom[0x7FC0:0x7FD5] = TITLE.ljust(21).encode("ascii")


def fix_checksum(rom):
    rom[0x7FDC:0x7FE0] = b"\xff\xff\x00\x00"
    s = sum(rom) & 0xFFFF
    rom[0x7FDC:0x7FDE] = (s ^ 0xFFFF).to_bytes(2, "little")
    rom[0x7FDE:0x7FE0] = s.to_bytes(2, "little")


def build(music=True, gfx=True, log=print):
    rom = load_original()
    rom += b"\xff" * (0x200000 - len(rom))
    rom[0x7FD7] = 0x0B                          # ROM size: 16 Mbit (the bike taxi: banks $20-$23)

    if music:
        blocks, jump = read_stream(rom, STREAM)
        song, rep = aiw_song.build()
        free = nspc_song.free_after(aiw_song.REGIONS, song)
        import sfx_volume                   # its driver code takes the end of All I Want's region
        free[:] = [[a, min(e, sfx_volume.SPC_ORG) if e == sfx_volume.SPC_END else e] for a, e in free]
        assert not any(a < sfx_volume.SPC_END and e > sfx_volume.SPC_ORG for a, e in free)
        ct, ct_reps = ct_songs.build(free)
        blocks, extra = patch_blocks(blocks, song + ct)
        stream = write_stream(blocks + extra, jump)
        assert NEW_STREAM + len(stream) <= STREAM_END, "the sound stream would run into bank $12"
        rom[NEW_STREAM:NEW_STREAM + len(stream)] = stream
        assert rom[BANK_BYTE - 2:BANK_BYTE + 1] == b"\xa9\x00\x01"
        rom[BANK_BYTE] = NEW_STREAM // 0x8000   # bank $10
        ct_songs.apply_courses(rom, log=log)
        ct_songs.apply_records(rom, log=log)
        log(f"music: All I Want (song 8, Mute City I, II, III), {rep['bars']} bars, {rep['bytes']} bytes")
        for r in ct_reps:
            log(f"music: {r['title']} (song {r['song']}, {r['courses']}), bars "
                f"{', '.join(f'{a}-{b}' for a, b in r['midi_sections'])}, {r['bytes']} bytes")
        log(f"music: sound stream now at $10:8000 ({len(stream)} bytes, {len(extra)} blocks "
            f"added); sound RAM left: {sum(e - a for a, e in free)} bytes")

    if gfx:
        import taxi_gfx
        import taxi_name
        taxi_gfx.apply(rom, log=log)
        taxi_name.apply(rom, log=log)

    if music:
        import sound_test
        sound_test.apply(rom, log=log)
        import sound_viz                    # live scopes for the sound test (needs sound_test)
        sound_viz.apply(rom, log=log)
        import practice_music               # practice's song pick (needs sound_test's trampoline)
        practice_music.apply(rom, log=log)
        sfx_volume.apply(rom, log=log)      # SFX VOLUME (needs sound_test's frame and the scopes' NMI)
        import options                      # the title's OPTIONS page and ENGINE (needs sfx_volume's menu)
        options.apply(rom, log=log)
        import attract_demo                 # the demo's car tiles and silence (chains sfx_volume's NMI)
        attract_demo.apply(rom, log=log)
        import bike                         # the bike taxi's graphics (sedan.py has its code)
        bike.write_graphics(rom, log=log)
        import biebar                       # Bie-Bar's graphics (sedan.py has its code)
        biebar.write_graphics(rom, log=log)
        import dinitial                     # Dinitial's graphics (sedan.py has its code)
        dinitial.write_graphics(rom, log=log)
        import sedan                        # the unlockable sedan (needs taxi_gfx's view tables; chains the NMI)
        sedan.apply(rom, log=log)
        import flyover                      # the Master ending flies the driven car (chains the NMI)
        flyover.apply(rom, log=log)
        import endings                      # the endings' text and car, the sedan's records (chains the NMI)
        endings.apply(rom, log=log)
        import grounded                     # the rivals sit on their shadows, not hover
        grounded.apply(rom, log=log)
        import sedan_stats                  # the sedan handles with the four taxis' average
        sedan_stats.apply(rom, log=log)
        import cab_demo                     # practice's CAB DEMO (chains the NMI: after the others)
        cab_demo.apply(rom, log=log)

    set_title(rom)
    fix_checksum(rom)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(rom)
    log(f"wrote {OUT}")
    return rom


if __name__ == "__main__":
    args = set(sys.argv[1:])
    build(music="--no-music" not in args, gfx="--no-gfx" not in args)
    if not args:
        import make_ips
        make_ips.main()
