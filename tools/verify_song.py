"""Play the encoded song through the music project's N-SPC interpreter (rom_midi.Nspc) on F-Zero's
sound RAM with the new blocks loaded, and compare every note-on with the arrangement."""
import sys
sys.path.insert(0, r"C:/Projects/music/tools")
import rom_midi as rm
import aiw_song

def boot_aram():
    """F-Zero's sound RAM as the boot upload leaves it (from the original ROM's stream)."""
    import build
    rom = build.load_original()
    A = bytearray(0x10000)
    for dest, data in build.read_stream(rom, build.STREAM)[0]:
        A[dest:dest + len(data)] = data
    return A


def check(aram_path, blocks, report):
    A = boot_aram() if aram_path is None else bytearray(open(aram_path, "rb").read())
    for a, b in blocks:
        A[a:a + len(b)] = b
    D = rm.Dialect("fzero", dur_rates=tuple(A[0x500:0x508]), velocities=tuple(A[0x508:0x518]))
    start = A[0x1FD6 + 16] | A[0x1FD7 + 16] << 8
    p = rm.Nspc(A, start, D, lambda i: (0, i, 0), loops=2)
    rec = p.run()
    got = {v: [] for v in range(8)}
    prog = {}
    offs = {}
    for e in sorted(rec.events):
        t, _, ch, kind = e[:4]
        if kind == "program": prog[ch] = e[5]
        if kind == "on": got[ch].append((t, e[4], prog[ch]))
        if kind == "off": offs.setdefault(ch, []).append((t, e[4]))
    total = report["bars"] * aiw_song.BAR
    bad = 0
    for v in range(5):
        want = []
        for s, e, b in report["voices"][v]:
            if b[0] == "tom":
                want.append((s, b[1] - 0x80, aiw_song.TOM))
            elif b[0] >= 0xCA:
                want.append((s, 0x24, b[0] - 0xCA + aiw_song.PERC_BASE))
            else:
                want.append((s, b[0] - 0x80, None))
        g1 = [x for x in got[v] if x[0] < total]
        g2 = [(t - total, k, i) for t, k, i in got[v] if t >= total]
        ok = len(g1) == len(want) and all(a[0] == b[0] and a[1] == b[1] and (b[2] is None or a[2] == b[2]) for a, b in zip(g1, want))
        loop_ok = [(t, k) for t, k, _ in g2] == [(t, k) for t, k, _ in g1][:len(g2)]
        print(f"voice {v}: {len(g1)} notes (want {len(want)}) {'OK' if ok else 'MISMATCH'}; second pass {'matches' if loop_ok else 'DIFFERS'} ({len(g2)} notes)")
        if not ok:
            bad += 1
            for i, (a, b) in enumerate(zip(g1, want)):
                if a[:2] != b[:2]:
                    print("   first diff at", i, "got", a, "want", b); break
    print("song length", rec.seconds(total), "s; end tick", rec.end, "loop", rec.loop, "warnings", rec.warnings)
    return bad == 0, rec

if __name__ == "__main__":
    blocks, rep = aiw_song.build()
    ok, rec = check(sys.argv[1] if len(sys.argv) > 1 else None, blocks, rep)
    sys.exit(0 if ok else 1)
