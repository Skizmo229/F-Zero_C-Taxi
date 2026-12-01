"""Play every replaced course song through the music project's N-SPC interpreter
(rom_midi.Nspc) on the sound RAM the built ROM uploads, and compare each voice's key-ons
(time, note, instrument) with the arrangement, over the first pass and one more time round
the loop. Also checks that the new songs' data sits only in the old course songs' regions and
the free space, that every song number 8-17 points at one of the five songs, and that the
ROM's course table gives each league each song once.

    python tools/verify_songs.py                 # reads out/F-Zero C-Taxi.sfc
    python tools/verify_songs.py --fresh         # builds the blocks instead (no ROM needed)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, r"C:/Projects/music/tools")

import rom_midi as rm  # noqa: E402
import aiw_song  # noqa: E402
import build  # noqa: E402
import ct_songs  # noqa: E402
import nspc_song as N  # noqa: E402


def blocks_and_reports():
    aiw, aiw_rep = aiw_song.build()
    free = N.free_after(aiw_song.REGIONS, aiw)
    ct, reps = ct_songs.build(free)
    aiw_rep = dict(aiw_rep, name="aiw", title="All I Want", song=8, sections=[(1, aiw_rep["bars"])],
                   loop=0, inst={0: N.BASS, 1: N.GUITAR, 2: N.GUITAR, 3: N.BRASS, 4: None})
    return aiw + ct, [aiw_rep] + reps


def aram_from_rom(path):
    rom = open(path, "rb").read()
    bank = rom[build.BANK_BYTE]
    blocks, _ = build.read_stream(rom, (bank & 0x7F) * 0x8000)
    A = bytearray(0x10000)
    for dest, data in blocks:
        A[dest:dest + len(data)] = data
    return A


def check_song(A, rep):
    D = rm.Dialect("fzero", dur_rates=tuple(A[0x500:0x508]), velocities=tuple(A[0x508:0x518]))
    start = A[0x1FD6 + 2 * rep["song"]] | A[0x1FD7 + 2 * rep["song"]] << 8
    rec = rm.Nspc(A, start, D, lambda i: (0, i, 0), loops=2).run()
    got = {v: [] for v in range(8)}
    prog = {}
    for e in sorted(rec.events):
        t, _, ch, kind = e[:4]
        if kind == "program":
            prog[ch] = e[5]
        elif kind == "on":
            got[ch].append((t, e[4], prog.get(ch)))
    want, loop_tick, pass_len = N.expected(rep)
    ok = True
    lines = []
    for v in range(8):
        if v >= 5:
            if got[v]:
                ok = False
                lines.append(f"  voice {v}: {len(got[v])} notes, want none")
            continue
        first = [x for x in got[v] if x[0] < pass_len]
        again = [(t - pass_len + loop_tick, k, i) for t, k, i in got[v] if t >= pass_len]
        want2 = [w for w in want[v] if w[0] >= loop_tick]
        good1 = first == want[v]
        good2 = again == want2
        ok &= good1 and good2
        lines.append(f"  voice {v}: {len(first)} notes (want {len(want[v])}) {'OK' if good1 else 'MISMATCH'}; "
                     f"round the loop {len(again)} (want {len(want2)}) {'OK' if good2 else 'MISMATCH'}")
        for a, b in zip(first if not good1 else again, want[v] if not good1 else want2):
            if a != b:
                lines.append(f"     first difference: got {a}, want {b}")
                break
    tempos = sorted((e[0], round(e[4], 1)) for e in rec.events if e[3] == "tempo")
    secs = rec.seconds(pass_len)
    head = (f"song {rep['song']:2} {rep['title']}: {'OK' if ok else 'FAILED'}; pass {pass_len} ticks "
            f"({secs:.0f} s), loop from tick {loop_tick}; tempo events {tempos[:4]}"
            f"{' ...' if len(tempos) > 4 else ''}; warnings {sorted(rec.warnings) or 'none'}")
    return ok, [head] + lines


def check_places(blocks, reps):
    """New data only inside All I Want's regions, the four slots and nowhere else."""
    allowed = []
    table = [(ct_songs.SONG_TABLE + 2 * a, ct_songs.SONG_TABLE + 2 * a + 2) for a in ct_songs.ALIASES]
    for lo, hi in sorted(list(aiw_song.REGIONS) + list(ct_songs.SLOTS.values()) + table):
        if allowed and lo <= allowed[-1][1]:           # adjacent slots (16 and 17) join up
            allowed[-1][1] = max(allowed[-1][1], hi)
        else:
            allowed.append([lo, hi])
    bad = [(hex(a), len(d)) for a, d in blocks
           if not any(lo <= a and a + len(d) <= hi for lo, hi in allowed)]
    cover = sorted((a, a + len(d)) for a, d in blocks)
    overlap = [(hex(a), hex(b)) for (a, e), (b, _) in zip(cover, cover[1:]) if b < e]
    return not bad and not overlap, f"placement: outside the allowed regions {bad or 'none'}; overlaps {overlap or 'none'}"


def check_tables(A, rom):
    """Song 4 points at Inner Logic's playlist, song 5 still at the game's own results theme
    ($A080), and every song number 8-17 at a new song's (15 at Change the World's, for
    practice); the records screen asks for song 4; each course plays the song
    ct_songs.COURSES says (the ROM's table), each league each song once."""
    ok, lines = True, []
    starts = {s: ct_songs.SLOTS[s][0] for s in (4, 9, 12, 13, 15, 16)}
    starts[8] = aiw_song.PLAYLIST
    starts[5] = 0xA080
    if rom is not None:
        good = rom[ct_songs.RECORDS_SONG] == 4
        ok &= good
        lines.append(f"records screen ($03:8274) asks for song {rom[ct_songs.RECORDS_SONG]} "
                     f"{'OK' if good else 'WRONG, want 4'}")
    for n in [4, 5] + list(range(8, 18)):
        at = A[0x1FD6 + 2 * n] | A[0x1FD7 + 2 * n] << 8
        want = starts.get(n, starts.get(ct_songs.ALIASES.get(n)))
        ok &= at == want
        lines.append(f"song {n:2} -> ${at:04X} {'OK' if at == want else 'WRONG, want $%04X' % want}")
    if rom is not None:
        got = bytes(rom[ct_songs.COURSE_TABLE:ct_songs.COURSE_TABLE + 15])
        good = got == ct_songs.course_bytes()
        ok &= good
        lines.append(f"course table at ROM $03:9E68: {got.hex(' ')} {'OK' if good else 'WRONG'}")
        for league, courses in ct_songs.LEAGUES.items():
            songs = [8 + got[ct_songs.COURSE_NAMES.index(c)] for c in courses]
            lines.append(f"  {league}: " + ", ".join(f"{c} {s}" for c, s in zip(courses, songs)))
    return ok, lines


def main():
    blocks, reps = blocks_and_reports()
    if "--fresh" in sys.argv:
        A = bytearray(0x10000)
        rom = build.load_original()
        for dest, data in build.read_stream(rom, build.STREAM)[0] + blocks:
            A[dest:dest + len(data)] = data
        where = "fresh blocks"
        rom = None
    else:
        A = aram_from_rom(build.OUT)
        rom = open(build.OUT, "rb").read()
        mism = [hex(a) for a, d in blocks if bytes(A[a:a + len(d)]) != d]
        where = f"{build.OUT} (blocks match the ROM: {'yes' if not mism else 'NO ' + str(mism)})"
        if mism:
            print(where)
            return 1
    print("sound RAM from", where)
    ok, line = check_places(blocks, reps)
    print(line)
    good, lines = check_tables(A, rom)
    ok &= good
    print(chr(10).join(lines))
    for rep in reps:
        good, lines = check_song(A, rep)
        ok &= good
        print("\n".join(lines))
    print("ALL OK" if ok else "SOME FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
