"""F-Zero's sound driver (Nintendo's N-SPC, the 1990 version) as the course songs here use it:
the encoder that All I Want (aiw_song.py) and the Crazy Taxi songs (ct_songs.py) share.

A song is five voices (0 bass, 1-2 guitar root and fifth, 3 the vocal line, 4 drums; voices 5-7
are the engine's and the sound effects'), each a list of (start, end, bytes) on the song's own
timeline: driver ticks, 48 to a quarter, BAR to a 4/4 bar. Every F-Zero instrument is tuned so
the driver's note n sounds MIDI key n + 12.

Encoding: each voice is cut into bars, and each bar is encoded on its own: it restates its
instrument, note length and gate. So identical bars are identical bytes, and repeated runs of
bars become subroutines (the driver's EF call, with a repeat count; one level, as the driver
allows). A song is one or more sections played in order (an intro, then the part that loops),
and the playlist jumps back to its loop section forever.
"""
from collections import defaultdict

BAR = 192
BASS, GUITAR, BRASS = 0x08, 0x0E, 0x17
KICK, SNARE, HAT, TOM = 0x11, 0x14, 0x15, 0x1C
# The toms' driver notes for General MIDI's tom keys (low floor 41 to high 50, GM's spacing).
# F-Zero's tom ($1C) is a short attack and then a held sine, an octave above the other
# instruments' tuning: its note n rings at MIDI key n + 24 (note 30: 184 Hz, measured in a
# Mesen recording). So these are notes 20-31, where F-Zero's own songs play it (16-30), and
# Change the World's toms match the record's (high 178, mid 122, floor 104 Hz). Until
# 2026-11-25 the songs used notes 34-40, taking the tuning to be n + 12 like the other
# instruments: an octave high, a synth "boop" rather than a tom.
TOM_NOTES = {41: 20, 43: 22, 45: 23, 47: 26, 48: 29, 50: 31}
PERC_BASE = KICK
# F-Zero's gate rates ($0500): a note keys off after length * rate / 256 ticks
RATES = (0x32, 0x65, 0x7F, 0x98, 0xB2, 0xCB, 0xE5, 0xFC)
VEL = 15                            # flat velocities, as the MIDI has them; levels are ED volumes


def note_byte(key):
    n = key - 12
    assert 0 <= n < 72, key
    return 0x80 + n


def perc(inst):
    return 0xCA + inst - PERC_BASE


def by_onset(notes):
    groups = defaultdict(list)
    for s, e, k in notes:
        groups[s].append((k, e))
    return [(s, sorted(groups[s])) for s in sorted(groups)]


def mono(events):
    """[(start, end, bytes)] sorted, cut so none overlaps the next."""
    events = sorted(events)
    out = []
    for i, (s, e, b) in enumerate(events):
        if i + 1 < len(events):
            e = min(e, events[i + 1][0])
        if e > s:
            out.append((s, e, b))
    return out


def gate_for(length, dur, default=7):
    """Gate index for a slot of `length` ticks sounding `dur`; the driver keys off at
    length * rate >> 8 (at least 1) or 2 ticks before the slot ends."""
    def sounds(r):
        return min(max(1, length * RATES[r] >> 8), length - 2) if length > 2 else 1
    if abs(sounds(default) - dur) <= 3:
        return default
    return min(range(8), key=lambda r: (abs(sounds(r) - dur), r != default))


def segments(events, total, legato=24):
    """Cover [0, total) with (start, length, kind, bytes, gate): kind 'n' note, 'r' rest."""
    out, t = [], 0
    for i, (s, e, b) in enumerate(events):
        if s > t:
            out.append((t, s - t, "r", [], 0))
        nxt = events[i + 1][0] if i + 1 < len(events) else total
        dur = e - s
        if nxt - e >= legato:                    # a real rest follows: end the note there
            ln = max(6, -(-dur // 6) * 6)
            out.append((s, ln, "n", b, 7))
            if nxt > s + ln:
                out.append((s + ln, nxt - s - ln, "r", [], 0))
        else:
            out.append((s, nxt - s, "n", b, gate_for(nxt - s, dur)))
        t = nxt
    if t < total:
        out.append((t, total - t, "r", [], 0))
    return out


def chunks(length):
    """Split a length into pieces of at most 127 ticks (96 where it can)."""
    out = []
    while length > 127:
        out.append(96)
        length -= 96
    out.append(length)
    return out


def bar_items(segs, bars):
    """Per bar: [(length, kind, bytes, gate)], notes cut at bar lines continue as ties ('t')."""
    out = [[] for _ in range(bars)]
    for s, ln, kind, b, g in segs:
        t, first = s, True
        while t < s + ln:
            bar = t // BAR
            piece = min(s + ln, (bar + 1) * BAR) - t
            for c in chunks(piece):
                if kind == "r":
                    out[bar].append((c, "r", [], 0))
                else:
                    out[bar].append((c, "n" if first else "t", b, g))
                first = False
            t += piece
    return out


def encode_bar(items, inst_byte):
    """A bar's bytes, restating its instrument, note length and gate so it stands alone.

    The instrument goes first in every bar because sound effects borrow music voices (the
    race's countdown takes voices 3 and 4): while one plays, the driver notes the song's
    instrument change but doesn't write it to the DSP, and doesn't restore it afterwards.
    For the drums it is percussion byte $CA (the kick), which later kick notes then don't
    need to set again."""
    out, cur_len, cur_qv, inst = [0xE0, inst_byte], None, None, None
    for ln, kind, b, g in items:
        if kind == "cmd":                       # a command at this point (a tempo change)
            out += b
            continue
        qv = (g << 4) | VEL
        pre, note = [], []
        if kind == "n":
            if b[0] == "tom":
                if inst != TOM:
                    pre = [0xE0, TOM]
                    inst = TOM
                note = [b[1]]
            else:
                note = list(b)
                if b[0] >= 0xCA:
                    inst = None
        elif kind == "t":
            note = [0xC8]
        else:
            note = [0xC9]
        out += pre
        sounding = kind != "r"
        if ln != cur_len or (sounding and qv != cur_qv):
            out.append(ln)
            cur_len = ln
            if sounding and qv != cur_qv:
                out.append(qv)
                cur_qv = qv
        out += note
    return bytes(out)


def factor(bar_bytes):
    """Greedy: turn repeated runs of bars into subroutines (one level, as the driver allows).
    Returns (items, subs): items are ('bars', [ids]) or ('call', sub, count)."""
    ids, uniq = [], {}
    for b in bar_bytes:
        ids.append(uniq.setdefault(b, len(uniq)))
    size = {i: len(b) for b, i in uniq.items()}
    seq = [("b", i) for i in ids]               # current track: bars or calls
    subs = []
    while True:
        best = None
        n = len(seq)
        for L in range(1, 33):
            seen = {}
            for i in range(n - L + 1):
                win = seq[i:i + L]
                if any(k != "b" for k, *_ in win):
                    continue
                key = tuple(x[1] for x in win)
                seen.setdefault(key, []).append(i)
            for key, pos in seen.items():
                if len(pos) < 2 and not (len(pos) == 1 and False):
                    continue
                body = sum(size[x] for x in key)
                # non-overlapping occurrences, grouped into runs of back-to-back repeats
                occ, last = [], -L
                for p in pos:
                    if p >= last + L:
                        occ.append(p)
                        last = p
                runs = 1
                for a, b in zip(occ, occ[1:]):
                    if b != a + L:
                        runs += 1
                save = body * len(occ) - (body + 1) - 4 * runs
                if best is None or save > best[0]:
                    best = (save, key, occ)
        if best is None or best[0] <= 0:
            break
        _, key, occ = best
        L = len(key)
        sub = len(subs)
        subs.append(key)
        new, i, occ_set = [], 0, set(occ)
        while i < len(seq):
            if i in occ_set:
                count = 1
                while i + L * count in occ_set and count < 255:
                    count += 1
                new.append(("c", sub, count))
                i += L * count
            else:
                new.append(seq[i])
                i += 1
        seq = new
    rev = {i: b for b, i in uniq.items()}
    return seq, subs, rev


def merge(mem):
    """Join adjacent pieces into upload blocks [(address, bytes)]."""
    out = []
    for a in sorted(mem):
        if out and out[-1][0] + len(out[-1][1]) == a:
            out[-1] = (out[-1][0], out[-1][1] + mem[a])
        else:
            out.append((a, mem[a]))
    return out


# ------------------------------------------------------------------ songs with sections

def tempo_byte(bpm):
    """The driver's tempo: its timer ticks every 2 ms, so byte = BPM * 256 / 625."""
    return max(1, min(255, round(bpm * 256 / 625)))


ECHO_ON = [0xF5, 0x3F, 0x28, 0x28]       # echo on voices 0-5, volume $28 both sides


def song_head(tempo, echo_volume=0x28, echo_voices=0x3F):
    """Voice 0's commands at the song's start, as All I Want has them: tempo, master volume,
    echo on voices 0-5 at the game's level, echo delay 5 (the game's 10 KB buffer at $D000),
    feedback $28, and the percussion base. echo_volume=0 for a song that can be the first
    after power-on (the title's): the buffer then holds whatever sound RAM powered up with,
    and would play it as a loud burst until the echo has written over it (see quiet_echo)."""
    return [0xE9, 0x00, 0xE7, tempo, 0xE5, 0xF3, 0xF5, echo_voices, echo_volume, echo_volume,
            0xF7, 0x05, 0x28, 0x00, 0xFA, PERC_BASE]


def insert_commands(bars_items, events):
    """Put command bytes [(tick from the first bar, bytes)] into bar items, splitting the note
    or rest that spans the tick (a note goes on as a tie)."""
    for tick, cmd in sorted(events, reverse=True):
        bar, off = divmod(tick, BAR)
        if bar >= len(bars_items):
            continue
        items, pos, i = bars_items[bar], 0, 0
        while i < len(items) and pos + items[i][0] <= off:
            if pos == off:
                break
            pos += items[i][0]
            i += 1
        if i < len(items) and pos < off:
            ln, kind, b, g = items[i]
            first = (off - pos, kind, b, g)
            rest = (pos + ln - off, "r" if kind == "r" else "t", b, g)
            items[i:i + 1] = [first, rest]
            i += 1
        items.insert(i, (0, "cmd", list(cmd), 0))
    return bars_items


def section_tracks(bar_bytes, sections):
    """Factor one voice's bars over all its sections at once, so they share subroutines.
    -> (per section: [('b', id) | ('c', sub, count)], subs, id -> bytes)."""
    played, marks = [], []
    for k, (a, b) in enumerate(sections):
        if k:
            played.append(b"\xffSECTION%d" % k)        # unique: no run can cross it
        marks.append(len(played))
        played += bar_bytes[a - 1:b]
    seq, subs, rev = factor(played)
    out, cur = [], []
    for item in seq:
        if item[0] == "b" and rev[item[1]].startswith(b"\xffSECTION"):
            out.append(cur)
            cur = []
        else:
            cur.append(item)
    out.append(cur)
    return out, subs, rev


def encode_song(name, voices, inst_bytes, sections, loop, tempo, mix, tempo_events=(), legato=24,
                quiet_echo=0, echo_voices=0x3F):
    """The song's pieces, with symbolic call targets, ready for layout.

    voices: {v: [(start, end, bytes)]}; sections: [(first bar, last bar)], 1-based, played in
    order, then the playlist jumps back to sections[loop] forever; tempo: the tempo byte at the
    first section's start; tempo_events: [(tick from bar 1, tempo byte)] (later changes; each
    section that the loop lands on restates its tempo). mix: {v: (volume, pan)}. legato: a gap
    shorter than this (ticks) before the next note is held over, a longer one is a rest.
    quiet_echo: if set, the song starts with echo volume 0 and turns it up this many ticks
    into its first section (the echo buffer's power-on junk has died away by then: one pass
    is 80 ms, and feedback $28 keeps about a third of it each pass). echo_voices: the echo's
    voice mask (EON; $3F is voices 0-5).
    -> blobs {name: bytes}, calls {blob: [(offset, sub blob)]}, report"""
    bars = max(b for _, b in sections)
    total = bars * BAR
    tempo_at = lambda tick: ([tempo] + [t for at, t in sorted(tempo_events) if at <= tick])[-1]
    blobs, calls, per_voice = {}, {}, {}
    for v in range(5):
        evs = [(s, min(e, total), b) for s, e, b in voices.get(v, []) if s < total]
        segs = segments(evs, total, legato)
        items = bar_items(segs, bars)
        if v == 0 and (tempo_events or quiet_echo):
            cmds = [(t, [0xE7, b]) for t, b in tempo_events]
            if quiet_echo:
                cmds.append(((sections[0][0] - 1) * BAR + quiet_echo, [0xF5, echo_voices, 0x28, 0x28]))
            items = insert_commands(items, cmds)
        enc = [encode_bar(it, inst_bytes[v]) for it in items]
        tracks, subs, rev = section_tracks(enc, sections)
        size = 0
        for si, key in enumerate(subs):
            blobs[f"{name}v{v}s{si}"] = b"".join(rev[i] for i in key) + b"\0"
            size += len(blobs[f"{name}v{v}s{si}"])
        for k, seq in enumerate(tracks):
            head = []
            if k == 0:
                head = (song_head(tempo, 0 if quiet_echo else 0x28, echo_voices) if v == 0 else []) + \
                       [0xED, mix[v][0], 0xE1, mix[v][1]]
            elif k == loop and v == 0 and tempo_events:
                head = [0xE7, tempo_at((sections[k][0] - 1) * BAR)]
            out, fix = bytearray(head), []
            for item in seq:
                if item[0] == "b":
                    out += rev[item[1]]
                else:
                    fix.append((len(out) + 1, f"{name}v{v}s{item[1]}"))
                    out += bytes([0xEF, 0, 0, item[2]])
            out += b"\0"
            blobs[f"{name}v{v}k{k}"] = bytes(out)
            calls[f"{name}v{v}k{k}"] = fix
            size += len(out)
        per_voice[v] = size
    report = {"name": name, "sections": list(sections), "loop": loop, "bars": bars,
              "per_voice": per_voice, "voices": voices, "inst": dict(inst_bytes)}
    return blobs, calls, report


def layout(songs, free):
    """Place songs [(blobs, calls, report, playlist address)] in `free` [[start, end), ...]
    (updated): each song's playlist and section headers first, at the address its song-table
    entry points to (which must start a free region), then every song's pieces, biggest first,
    wherever there's room. -> {address: bytes}; each report gets "bytes" and "pieces"."""
    for _, _, report, at in songs:
        n = len(report["sections"])
        region = next((r for r in free if r[0] == at), None)
        assert region is not None, f"{report['name']}: ${at:04X} doesn't start a free region"
        head_len = 2 * (n + 2) + 16 * n
        assert region[1] - region[0] >= head_len
        region[0] += head_len
    pieces = [(len(data), report["name"], b) for blobs, _, report, _ in songs for b, data in blobs.items()]
    owner = {b: (blobs, calls) for blobs, calls, _, _ in songs for b in blobs}
    placed = {}
    for size, name, b in sorted(pieces, key=lambda p: (-p[0], p[1], p[2])):
        for r in free:
            if r[1] - r[0] >= size:
                placed[b] = r[0]
                r[0] += size
                break
        else:
            raise SystemExit(f"{name}: out of sound RAM placing {b} ({size} bytes); "
                             f"free: {[(hex(a), e - a) for a, e in free]}")
    mem = {}
    for b, addr in placed.items():
        blobs, calls = owner[b]
        data = bytearray(blobs[b])
        for off, sub in calls.get(b, []):
            data[off] = placed[sub] & 0xFF
            data[off + 1] = placed[sub] >> 8
        mem[addr] = bytes(data)
    for blobs, _, report, at in songs:
        name, n = report["name"], len(report["sections"])
        pl_len = 2 * (n + 2)
        pl = bytearray()
        for k in range(n):
            pl += (at + pl_len + 16 * k).to_bytes(2, "little")
        pl += (0x00FF).to_bytes(2, "little") + (at + 2 * report["loop"]).to_bytes(2, "little")
        for k in range(n):
            for v in range(8):
                pl += (placed[f"{name}v{v}k{k}"] if v < 5 else 0).to_bytes(2, "little")
        mem[at] = bytes(pl)
        report["pieces"] = {b: placed[b] for b in blobs}
        report["bytes"] = len(pl) + sum(len(d) for d in blobs.values())
    return mem


def free_after(regions, blocks):
    """The parts of `regions` [(start, end)] that `blocks` [(address, bytes)] don't cover."""
    out = []
    for a, e in regions:
        cuts = sorted((max(a, s), min(e, s + len(d))) for s, d in blocks if s < e and s + len(d) > a)
        pos = a
        for s, t in cuts:
            if s > pos:
                out.append([pos, s])
            pos = max(pos, t)
        if pos < e:
            out.append([pos, e])
    return out


def expected(report, perc_base=PERC_BASE, tom=TOM):
    """What the song should key on, per voice, in play order: [(tick, driver note, instrument)]
    for the first pass, plus the tick where the loop section starts and the pass's length."""
    out, offset, loop_tick = {v: [] for v in range(5)}, 0, 0
    for k, (a, b) in enumerate(report["sections"]):
        lo, hi = (a - 1) * BAR, b * BAR
        if k == report["loop"]:
            loop_tick = offset
        for v in range(5):
            for s, e, x in report["voices"].get(v, []):
                if lo <= s < hi:
                    t = s - lo + offset
                    if x[0] == "tom":
                        out[v].append((t, x[1] - 0x80, tom))
                    elif x[0] >= 0xCA:
                        out[v].append((t, 0x24, x[0] - 0xCA + perc_base))
                    else:
                        out[v].append((t, x[0] - 0x80, report["inst"][v]))
        offset += hi - lo
    return out, loop_tick, offset
