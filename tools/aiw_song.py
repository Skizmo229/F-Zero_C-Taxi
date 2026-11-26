"""All I Want (The Offspring) as F-Zero course music.

Sam Beddoes's MIDI (C:/Projects/music/aiw/Alliwant.mid, the one the music project's F-Zero
rendition plays) arranged for the five voices F-Zero's sound driver gives a course's song
(voices 5-7 are the engine and sound effects), and encoded as the driver's own sequence data
(Nintendo's N-SPC, the 1990 version) for the sound RAM:

    voice 0  bass           MIDI ch 1 (Fretless Bass)        F-Zero instrument 08, fretless bass
    voice 1  guitar, root   MIDI ch 3's chords, lowest note  instrument 0E, lead guitar
    voice 2  guitar, fifth  MIDI ch 3's chords, next note    instrument 0E
    voice 3  vocal line     MIDI ch 5, the verses' echo      instrument 17, synth brass (held)
                            answers (ch 7) in its gaps
    voice 4  drums          MIDI ch 10: kick, snare, toms;   instruments 11 kick, 14 snare,
                            hats only where nothing else     15 hi-hat, 1C tom
                            hits; crash/splash on the kick
                            they always land on

Channel numbers above are 1-based, as in the music project's notes. The guitars take the MIDI's
upper guitar (ch 3, an octave over ch 2): the game's guitar sample sits there, and the lower
one doubles the bass. Every F-Zero instrument is tuned so the driver's note n sounds MIDI key
n + 12 (checked against the DSP's pitch registers in a race).

Ticks are the driver's, 48 to a quarter (the MIDI's 240 scale by 1/5 exactly; every note
lands on a 6-tick grid). Tempo byte 74 = 180.7 BPM (the driver's timer ticks every 2 ms).

Space: the song table entry for song 8 (Mute City, ARAM $1FE6) stays at $2438; Mute City's
own data there ($2438-$2973) is replaced, and the song spills into two regions nothing in
the game uses ($C90D-$CFFF under the echo buffer, $3E66-$3FFF after the sample directory's
neighbour). Bars are encoded self-contained (each restates its note length and gate), so
repeated bars and phrases become subroutines (the driver's EF call, with a repeat count).
That encoder is nspc_song.py, which the other four Crazy Taxi songs (ct_songs.py) share; they
take what this song leaves free in those regions.
"""
import os
from collections import defaultdict

import mido

from nspc_song import TOM_NOTES as N_TOM_NOTES  # noqa: E402
from nspc_song import (BAR, BASS, GUITAR, BRASS, KICK, SNARE, HAT, TOM, PERC_BASE, RATES, VEL,  # noqa: F401
                       note_byte, perc, by_onset, mono, gate_for, segments, chunks, bar_items,
                       encode_bar, factor, merge)

MIDI = r"C:/Projects/music/aiw/Alliwant.mid"
TEMPO = 74

REGIONS = [(0x2438, 0x2974), (0xC90D, 0xD000), (0x3E66, 0x4000)]
PLAYLIST = 0x2438                   # song 8's entry in the song table points here

# Mix: (volume, pan). Pan 10 is the centre, higher is left. Set from the samples' RMS (the
# snare's sample is 7 dB hotter than the guitar's): guitars, two voices, about level with the
# bass and kick, the snare 2 dB over, the vocal a little over the band, as in the music
# project's "lead 50%" pick. The guitars are split left and right. Not yet checked by ear.
MIX = {
    0: (0xC0, 10),      # bass
    1: (0xB0, 13),      # guitar root, left
    2: (0xA8, 7),       # guitar fifth, right
    3: (0xD0, 10),      # vocal
    4: (0xB0, 10),      # drums
}
# Drum pitches (driver notes): kick, snare and hats play as percussion (note $A4); the toms
# by General MIDI key, the songs' shared map (nspc_song.TOM_NOTES: high floor tom 43 at
# about 130 Hz, hi-mid tom 48 at about 174 Hz).
TOM_NOTES = {k: N_TOM_NOTES[k] for k in (43, 48)}






# ------------------------------------------------------------------ the MIDI

def load(path=MIDI):
    mf = mido.MidiFile(path)
    sc = 48 / mf.ticks_per_beat
    notes = defaultdict(list)
    for tr in mf.tracks:
        t, on = 0, {}
        for m in tr:
            t += m.time
            if m.type == "note_on" and m.velocity > 0:
                on[(m.channel, m.note)] = t
            elif m.type in ("note_off", "note_on") and (m.channel, m.note) in on:
                s = on.pop((m.channel, m.note))
                notes[m.channel].append((round(s * sc), round(t * sc), m.note))
    end = max(e for ch in notes.values() for _, e, _ in ch)
    bars = -(-end // BAR)
    return {c: sorted(v) for c, v in notes.items()}, bars






def arrange(notes):
    """Five voices: [(start, end, bytes)] each, monophonic."""
    v = {}
    v[0] = mono([(s, e, [note_byte(k)]) for s, e, k in notes[0]])
    chords = by_onset(notes[2])
    v[1] = mono([(s, ks[0][1], [note_byte(ks[0][0])]) for s, ks in chords])
    v[2] = mono([(s, ks[1][1], [note_byte(ks[1][0])]) for s, ks in chords if len(ks) > 1])
    lead = [(s, ks[-1][1], [note_byte(ks[-1][0])]) for s, ks in by_onset(notes[4])]
    busy = [(s, e) for s, e, _ in lead]
    for s, e, k in notes[6]:                    # the echo answers, where the vocal rests
        if not any(a < e and s < b for a, b in busy):
            lead.append((s, e, [note_byte(k)]))
    v[3] = mono(lead)
    drums = []
    for s, hits in by_onset(notes[9]):
        keys = {k for k, _ in hits}
        if keys & {40, 38}:
            b = [perc(SNARE)]
        elif keys & {35, 36, 55, 57, 49}:
            b = [perc(KICK)]
        elif keys & set(TOM_NOTES):
            k = min(keys & set(TOM_NOTES))
            b = ["tom", 0x80 + TOM_NOTES[k]]
        elif keys & {42, 44, 46, 51, 53}:
            b = [perc(HAT)]
        else:
            continue
        drums.append((s, s + 6, b))
    # drums ring until the next hit
    v[4] = [(s, drums[i + 1][0] if i + 1 < len(drums) else s + 24, b) for i, (s, e, b) in enumerate(drums)]
    return v


# ------------------------------------------------------------------ the song

def build():
    notes, bars = load()
    voices = arrange(notes)
    total = bars * BAR
    tracks = {}
    inst_bytes = {0: BASS, 1: GUITAR, 2: GUITAR, 3: BRASS, 4: perc(KICK)}
    for v in range(5):
        segs = segments(voices[v], total)
        tracks[v] = [encode_bar(items, inst_bytes[v]) for items in bar_items(segs, bars)]
    heads = {
        0: [0xE9, 0x00, 0xE7, TEMPO, 0xE5, 0xF3, 0xF5, 0x3F, 0x28, 0x28, 0xF7, 0x05, 0x28, 0x00,
            0xFA, PERC_BASE],
        1: [], 2: [], 3: [], 4: [],          # instruments: at the start of every bar
    }
    for v, (vol, pan) in MIX.items():
        heads[v] += [0xED, vol, 0xE1, pan]

    # blobs: name -> (bytes with symbolic call targets); laid out after
    blobs = {}
    calls = {}                       # blob -> [(offset, sub blob name)]
    for v in range(5):
        seq, subs, rev = factor(tracks[v])
        for si, key in enumerate(subs):
            blobs[f"v{v}s{si}"] = b"".join(rev[i] for i in key) + b"\0"
        out = bytearray(heads[v])
        fix = []
        for item in seq:
            if item[0] == "b":
                out += rev[item[1]]
            else:
                fix.append((len(out) + 1, f"v{v}s{item[1]}"))
                out += bytes([0xEF, 0, 0, item[2]])
        out += b"\0"
        blobs[f"v{v}"] = bytes(out)
        calls[f"v{v}"] = fix

    # layout: playlist + section first, at $2438
    head_len = 6 + 16
    placed = {}
    free = [[a, b] for a, b in REGIONS]
    free[0][0] += head_len
    for name in sorted(blobs, key=lambda n: -len(blobs[n])):
        n = len(blobs[name])
        for r in free:
            if r[1] - r[0] >= n:
                placed[name] = r[0]
                r[0] += n
                break
        else:
            raise SystemExit(f"out of sound RAM placing {name} ({n} bytes); "
                             f"free: {[(hex(a), b - a) for a, b in free]}")
    mem = {}
    for name, data in blobs.items():
        data = bytearray(data)
        for off, sub in calls.get(name, []):
            data[off] = placed[sub] & 0xFF
            data[off + 1] = placed[sub] >> 8
        mem[placed[name]] = bytes(data)
    section = PLAYLIST + 6
    pl = bytearray()
    for w in (section, 0x00FF, PLAYLIST):
        pl += w.to_bytes(2, "little")
    for v in range(8):
        pl += (placed[f"v{v}"] if v < 5 else 0).to_bytes(2, "little")
    mem[PLAYLIST] = bytes(pl)
    used = sum(len(b) for b in mem.values())
    report = {
        "bars": bars,
        "bytes": used,
        "room": sum(b - a for a, b in REGIONS),
        "per_voice": {v: len(blobs[f"v{v}"]) + sum(len(blobs[k]) for k in blobs if k.startswith(f"v{v}s"))
                      for v in range(5)},
        "free": [(hex(a), b - a) for a, b in free],
        "voices": voices,
    }
    return merge(mem), report


if __name__ == "__main__":
    blocks, rep = build()
    print(f"{rep['bars']} bars, {rep['bytes']} bytes of {rep['room']}; per voice {rep['per_voice']}")
    for a, b in blocks:
        print(f"  block ${a:04X} {len(b)} bytes")
    print("free after:", rep["free"])
