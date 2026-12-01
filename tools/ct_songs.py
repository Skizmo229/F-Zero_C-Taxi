"""Four more Crazy Taxi songs as F-Zero course music, arranged like All I Want (aiw_song.py),
so that each league's five races play all five songs: All I Want on its Mute City, and each of
these four on one of its other four courses. And two more off the courses: the title's
(also the results, records and credits) and practice's extra pick.

    python tools/ct_songs.py         # sizes, placement and the course map; writes nothing

    song  9  Them and Us (Bad Religion)          Big Blue, Red Canyon I, Red Canyon II
    song 12  Ten in 2010 (Bad Religion)          Sand Ocean, Port Town I, Port Town II
    song 13  Way Down the Line (The Offspring)   Death Wind I, White Land I, Death Wind II
    song 16  Don't Pick It Up (The Offspring)    Silence, White Land II, Fire Field
    song  4  Inner Logic (Bad Religion)          the title, the Expert credits; as song 5 the
                                                 results after each race and the records
    song 15  Change the World (The Offspring)    practice races, when it's picked

Until 2026-11-30 Inner Logic was song 16 and Change the World the title's song 4.

    Knight: Mute City I (8), Big Blue (9), Sand Ocean (12), Death Wind I (13), Silence (16)
    Queen:  Mute City II (8), Port Town I (12), Red Canyon I (9), White Land I (13), White Land II (16)
    King:   Mute City III (8), Death Wind II (13), Port Town II (12), Red Canyon II (9), Fire Field (16)

Which course plays which song is the game's own table at ROM $03:9E68 (one byte per internal
course index, song = 8 + byte; how the index comes from the league and course is in
songs/CANDIDATES.md); COURSES here is the new table. Way Down the Line takes slot 13, not
Death Wind's 17, because the sound driver plays Death Wind's wind on voices 3 and 4 whenever
song 17 plays ($0A40: cmp $04,#$11): no course plays song 17 now, so there's no wind.

The game's own themes for songs 9-17 are gone: their sound RAM is one pool for these four
songs (with what All I Want leaves free), and the song table's entries for the songs no
course plays any more (10, 11, 14, 15, 17) point at the new songs (ALIASES), so none points
at overwritten data. The new songs' playlists sit where their entries already point.

Five voices, as in All I Want: 0 bass (lowest note at each onset); 1, 2 the rhythm guitar's
root and fifth (its chord's two lowest notes); 3 the vocal line (top note), with a fill part
where the vocal rests; 4 drums (kick, snare, toms; crash and splash land on the kick; hats
only where nothing else hits; each hit rings to the next). Same instruments and mix as All I
Want. Notes are put on a 6-tick grid (a 32nd); that snaps strummed chords back together.
Where a MIDI writes the vocal an octave up (Way Down the Line, Ten in 2010: keys 74-81), it
goes down an octave, so every song's vocal sits where All I Want's does (MIDI keys 62-77).
Every song plays whole and loops back to its first bar, as All I Want does (Way Down the
Line from bar 14: its slow intro and the four bars after it are left out).
"""
import os
import sys
from collections import defaultdict

import mido

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import nspc_song as N  # noqa: E402
from aiw_song import MIX  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIDI_DIR = os.path.join(ROOT, "MIDI")
GRID = 6

# The course songs' own data regions in the original sound RAM (songs 9-17), all free now,
# and the title theme's (song 4).
SLOTS = {4: (0x3CC0, 0x3E66),           # the title theme's (Inner Logic takes song 4)
         9: (0x2974, 0x31D7), 10: (0x31D7, 0x3857), 11: (0x3857, 0x3BFA),
         12: (0xA22D, 0xA85A), 13: (0xA85A, 0xAEAF), 14: (0xAEAF, 0xB433),
         15: (0xB433, 0xBA81), 16: (0xBA81, 0xC2B3), 17: (0xC2B3, 0xC90D)}
SONG_TABLE = 0x1FD6             # sound RAM: two bytes per song number, its playlist's address
# Song numbers no course plays any more -> the new song their entry points at
ALIASES = {10: 12, 11: 16, 14: 13, 17: 13}
# The records screen (after a league, and the title's RECORDS) starts song 5, the game's own
# results theme. Its setup's LDA #$05 / STA $46 ($03:8274) asks for song 4, Inner Logic,
# instead.
RECORDS_SONG = 0x18000 + (0x8274 - 0x8000) + 1     # the immediate's file offset (bank $03)
# The results screen after every race asks for song 5 too, every frame (LDA #$05 / STA $46 at
# $00:CC41). Since 2026-12-01 it asks for song 7 (the user's pick: the sound test's SONG 7,
# number 06), F-Zero's own song whose use was never found.
RESULTS_SONG = 0x00000 + (0xCC41 - 0x8000) + 1     # the immediate's file offset (bank $00)
RESULTS_SONG_NUMBER = 7
INST = {0: N.BASS, 1: N.GUITAR, 2: N.GUITAR, 3: N.BRASS, 4: N.perc(N.KICK)}

# ROM $03:9E68: the song (minus 8) for each internal course index
COURSE_TABLE = 0x19E68
COURSE_NAMES = ["Big Blue", "Silence", "Sand Ocean", "Port Town I", "Death Wind I", "Red Canyon I",
                "Fire Field", "Mute City I", "White Land I", "Port Town II", "Death Wind II",
                "Red Canyon II", "Mute City II", "Mute City III", "White Land II"]
ORIGINAL_COURSES = bytes.fromhex("01 03 02 04 09 05 08 00 06 04 09 05 00 00 07")
COURSES = {"Big Blue": 9, "Silence": 16, "Sand Ocean": 12, "Port Town I": 12, "Death Wind I": 13,
           "Red Canyon I": 9, "Fire Field": 16, "Mute City I": 8, "White Land I": 13,
           "Port Town II": 12, "Death Wind II": 13, "Red Canyon II": 9, "Mute City II": 8,
           "Mute City III": 8, "White Land II": 16}
LEAGUES = {"Knight": ["Mute City I", "Big Blue", "Sand Ocean", "Death Wind I", "Silence"],
           "Queen": ["Mute City II", "Port Town I", "Red Canyon I", "White Land I", "White Land II"],
           "King": ["Mute City III", "Death Wind II", "Port Town II", "Red Canyon II", "Fire Field"]}


def part(track, shift=0, bars=None):
    """A MIDI track (index in the file), transposed `shift` semitones, optionally only the
    notes starting in bars (first, last), 1-based."""
    return (track, shift, bars)


SONGS = [
    dict(key="tau", title="Them and Us", artist="Bad Religion", song=9,
         midi="Bad Religion — Them and Us [MIDIfind.com].mid",
         # tracks: 0 bass, 1 rhythm guitar, 2 vocal, 3 lead guitar, 4 backing "ahs", 5 drums
         bass=[part(0)], guitar=[part(1)], guitar_fill=[],
         lead=[part(2)], fill=[part(3), part(4)], drums=[part(5)],
         sections=[(1, 109)], loop=0),
    dict(key="ten", title="Ten in 2010", artist="Bad Religion", song=12,
         midi="Bad Religion - Ten in 2010 (Mt-Ita 1997).mid",
         # tracks: 1 vocal (5 doubles it), 2 and 3 guitars (3 plays the solo, bars 61-80),
         # 4 bass (its first 16 notes, bars 7-10, are an electric piano), 6 violin (7 doubles
         # it), 8 drums. The solo and the piano go on the vocal's voice, which rests there.
         bass=[part(4, 0, (11, 999))], guitar=[part(2)], guitar_fill=[],
         lead=[part(1, -12)], fill=[part(6, -12), part(4, 0, (1, 10)), part(3, -12, (61, 80))],
         drums=[part(8)],
         # written in double time (260 BPM): encoded at 24 ticks to its quarter, so the driver
         # ticks 104 times a second, not 207 (at 207 it fell behind in races and the sound
         # test's scopes, up to 7% slow and uneven)
         tpq=24, grid=3,
         # from bar 3, where the guitar comes in: bars 1-2 of the MIDI are silent
         sections=[(3, 120)], loop=0),
    dict(key="wdtl", title="Way Down the Line", artist="The Offspring", song=13,
         midi="The Offspring - Way Down the Line (gerth, VGMusic).mid",
         # tracks: 1 Voc1, 2 Voc2, 3 bass, 4 drums (kick/snare/toms), 5 Guit1, 6 Guit2,
         # 9 drums (ride/hats), 8 and 10 the reggae outro's lead and chords (bars 100-108).
         # Guit1 to bar 12 (it plays the riff alone in 10-12), then Guit2's chords (Guit1
         # doubles them), then the outro's.
         bass=[part(3)], guitar=[part(5, 0, (1, 12)), part(6, 0, (13, 99)), part(10, 0, (100, 108))],
         guitar_fill=[], lead=[part(1, -12)], fill=[part(2, -12), part(8)],
         drums=[part(4), part(9)],
         # from bar 14, at 173 BPM throughout: the slow intro (bars 1-9, 132 BPM and a
         # slow-down) and the next four bars (10-13: the guitar riff alone, then the band's
         # first bar) are left out, at the user's request
         sections=[(14, 108)], loop=0),
    dict(key="dpiu", title="Don't Pick It Up", artist="The Offspring", song=16,
         midi="The Offspring - Don't Pick It Up (gerth, VGMusic).mid",
         # tracks: 1 Voc1, 2 Voc2, 3 bass, 4 drums, 5-6 Guit1 (the riff: arpeggios in bars
         # 2-8, an octave line in 9-16, then the chords), 7-8 Guit2 (the chords throughout),
         # 9-10 Guit3 (a few fills). Guit2 on the guitar voices; Guit1's intro line fills the
         # vocal's voice where the vocal rests (bars 2-16).
         bass=[part(3)], guitar=[part(8)], guitar_fill=[],
         lead=[part(1, -12)], fill=[part(2, -12), part(6, 0, (2, 16))], drums=[part(4)],
         # from bar 2 (bar 1 is silent) to 77, at 175 BPM throughout: the last two bars (the
         # final chords, slowing to 143 and 90 BPM) are left out, so it loops straight back
         # into the intro
         sections=[(2, 77)], loop=0),
    dict(key="il", title="Inner Logic", artist="Bad Religion", song=4,
         midi="Bad Religion - Inner Logic (Fred the Necromancer, VGMusic).mid",
         # no programs or names in the file: 1 the melody (it carries the lyric events),
         # 2 and 6 chords, 3 a single-note guitar riff, 4 bass, 5 drums
         bass=[part(4)], guitar=[part(2), part(6)], guitar_fill=[part(3)],
         lead=[part(1)], fill=[], drums=[part(5)],
         # from bar 3, where the bass and drums come in, at 150 BPM throughout: the guitar's
         # two-bar intro at 120 BPM (and the melody's pickup note) is left out
         sections=[(3, 120)], loop=0,
         # the title's song is the first after power-on: echo off for its first beat, or the
         # echo buffer's power-on junk comes out as a loud pop (nspc_song.encode_song)
         quiet_echo=48),
    dict(key="ctw", title="Change the World", artist="The Offspring", song=15,
         midi="The Offspring - Change the World (Denis Zalevsky).mid",
         # tracks: 1 Voc1, 2 Guit1 (the intro riff, bars 10-41 and 126-157), 3 bass, 4 and 7
         # drums, 5 Guit2 (the chords), 6 Voc2 (a few backing notes); 8 and 9 double 2 and 5.
         # The riff plays on the guitar voices where Guit2 has no chords (bars 10-25,
         # 126-141), and on the vocal's voice in bars 26-33, where the chords come in.
         bass=[part(3)], guitar=[part(5)], guitar_fill=[part(2)],
         lead=[part(1, -12)], fill=[part(6, -12), part(2, 0, (26, 33))], drums=[part(4), part(7)],
         # The intro's groove (bars 2-32 and 118-148, as the MIDI's drum track 4 marks them)
         # is written from the record instead (the user's copy of Crazy Taxi's main-menu
         # music): kick on the beats and toms stepping down on the off-beats, high-mid-floor
         # in one bar and mid-floor in the next. The MIDI has the floor tom on every eighth
         # and its accents elsewhere. F-Zero's tom ($1C) is a short attack and then a held
         # sine: its driver note 34 rings at about 220 Hz, so the record's toms (about 178,
         # 122 and 104 Hz) are notes 29, 23 and 20 (nspc_song.TOM_NOTES, as all the songs'
         # toms). The higher toms win over a kick on the same beat (the floor tom gives way).
         lead_toms={43, 45, 47, 48, 50},
         groove=dict(track=4, alt=47, signature=[(0, 36), (48, 36), (48, 45), (96, 36), (120, 45),
                                                 (144, 36), (144, 43)],
                     a=["K", "H", "K", "M", "K", "F", "K", None],
                     b=["K", "M", "K", "F", "K", None, "K", None],
                     toms={"H": 29, "M": 23, "F": 20}),
         # and the drums stay out of the echo: its 80 ms repeat doubled every hit of the
         # drums-only intro
         echo_voices=0x2F,
         # from bar 2 (bar 1 is silent); 152 BPM, then 165 from bar 34. Bars 118-149 (the
         # intro's groove and riff again, at 150 BPM) are left out since 2026-11-30, so the
         # bar-117 chorus goes straight on to bar 150: with the results theme (song 5) back,
         # the songs were 20-odd bytes over sound RAM, and this practice-only song (4:37
         # whole) was the one to cut.
         sections=[(2, 117), (150, 186)], loop=0),
]
PLAYS = {4: "the title, records and credits", 15: "practice races (picked)"}
for _s in SONGS:
    _s["courses"] = ", ".join(c for c in COURSE_NAMES if COURSES[c] == _s["song"]) or PLAYS[_s["song"]]


# ------------------------------------------------------------------ the MIDI

def load(path, tpq=48, grid=GRID):
    """-> {track: [(start, end, key)]} in driver ticks (`tpq` to a MIDI quarter) on a `grid`,
    [(tick, BPM)] tempo changes."""
    mf = mido.MidiFile(path)
    sc = tpq / mf.ticks_per_beat
    q = lambda t: round(t * sc / grid) * grid
    tracks, tempos = defaultdict(list), []
    for ti, tr in enumerate(mf.tracks):
        t, on = 0, {}
        for m in tr:
            t += m.time
            if m.type == "set_tempo":
                tempos.append((q(t), mido.tempo2bpm(m.tempo)))
            elif m.type == "note_on" and m.velocity > 0:
                on[(m.channel, m.note)] = t
            elif m.type in ("note_off", "note_on") and (m.channel, m.note) in on:
                s = on.pop((m.channel, m.note))
                qs, qe = q(s), q(t)
                tracks[ti].append((qs, max(qe, qs + grid), m.note))
    return {k: sorted(v) for k, v in tracks.items()}, sorted(tempos)


def notes_of(tracks, parts, fold=True, bar=N.BAR):
    """The parts' notes; `bar` is a MIDI bar's length in driver ticks (for parts' bar ranges)."""
    out = []
    for tr, shift, bars in parts:
        for s, e, k in tracks.get(tr, []):
            if bars and not ((bars[0] - 1) * bar <= s < bars[1] * bar):
                continue
            k += shift
            while fold and k < 24:
                k += 12
            while fold and k > 83:
                k -= 12
            out.append((s, e, k))
    return sorted(out)


# ------------------------------------------------------------------ the arrangement

TOM_NOTES = N.TOM_NOTES
SNARES = {37, 38, 39, 40}
KICKS = {35, 36, 49, 52, 55, 57}         # crash, china and splash land on the kick
HATS = {42, 44, 46, 51, 53, 59}


def overlaps(spans, s, e):
    return any(a < e and s < b for a, b in spans)


def arrange(spec, tracks):
    nb = N.note_byte
    bar = 4 * spec.get("tpq", 48)
    notes = lambda parts, fold=True: notes_of(tracks, parts, fold, bar)
    v = {}
    v[0] = N.mono([(s, ks[0][1], [nb(ks[0][0])]) for s, ks in N.by_onset(notes(spec["bass"]))])
    chords = N.by_onset(notes(spec["guitar"]))
    spans = [(s, max(e for _, e in ks)) for s, ks in chords]
    for s, ks in N.by_onset(notes(spec["guitar_fill"])):
        if not overlaps(spans, s, max(e for _, e in ks)):
            chords.append((s, ks))
    chords.sort()
    v[1] = N.mono([(s, ks[0][1], [nb(ks[0][0])]) for s, ks in chords])
    v[2] = N.mono([(s, ks[1][1], [nb(ks[1][0])]) for s, ks in chords if len(ks) > 1])
    lead = [(s, ks[-1][1], [nb(ks[-1][0])]) for s, ks in N.by_onset(notes(spec["lead"]))]
    busy = [(s, e) for s, e, _ in lead]
    for s, e, k in notes(spec["fill"]):
        if not overlaps(busy, s, e):
            lead.append((s, e, [nb(k)]))
    v[3] = N.mono(lead)
    drums = []
    tom_notes = spec.get("toms", TOM_NOTES)
    for s, hits in N.by_onset(notes(spec["drums"], fold=False)):
        keys = {k for k, _ in hits}
        toms = keys & set(tom_notes)
        lead = toms & spec.get("lead_toms", set())
        if keys & SNARES:
            b = [N.perc(N.SNARE)]
        elif lead:
            b = ["tom", 0x80 + tom_notes[max(lead)]]
        elif keys & KICKS:
            b = [N.perc(N.KICK)]
        elif toms:
            b = ["tom", 0x80 + tom_notes[min(toms)]]
        elif keys & HATS:
            b = [N.perc(N.HAT)]
        else:
            continue
        drums.append((s, b))
    g = spec.get("groove")
    if g:
        drums = groove(g, tracks, bar, drums)
    v[4] = [(s, drums[i + 1][0] if i + 1 < len(drums) else s + 24, b) for i, (s, b) in enumerate(drums)]
    return v


def groove(g, tracks, bar, drums):
    """Replace a drum pattern by hand: every bar whose notes in track g["track"] are exactly
    g["signature"] [(tick in the bar, key)] (ignoring g["alt"]) plays g["a"], or g["b"] where
    the g["alt"] key is also there; a pattern is eight eighths of "K" (kick), a key of
    g["toms"] (a tom at that driver note) or None (the last hit rings on)."""
    found = {}
    for t in sorted({s // bar for s, _, _ in tracks[g["track"]]}):
        evs = sorted((s - t * bar, k) for s, _, k in tracks[g["track"]] if t * bar <= s < (t + 1) * bar)
        if [x for x in evs if x[1] != g["alt"]] == g["signature"]:
            found[t] = g["b"] if any(k == g["alt"] for _, k in evs) else g["a"]
    out = [d for d in drums if d[0] // bar not in found]
    for t, pattern in found.items():
        for i, hit in enumerate(pattern):
            if hit == "K":
                out.append((t * bar + i * bar // 8, [N.perc(N.KICK)]))
            elif hit:
                out.append((t * bar + i * bar // 8, ["tom", 0x80 + g["toms"][hit]]))
    return sorted(out)


def tempo_plan(spec, tempos):
    """The tempo byte at the first section's start, and later changes [(tick, byte)] (where a
    MIDI has several on one tick, the last one). A song encoded at `tpq` ticks to a quarter
    plays at the MIDI's BPM * tpq / 48 in driver terms."""
    k = spec.get("tpq", 48) / 48
    start = (driver_sections(spec)[0][0] - 1) * N.BAR
    end = driver_sections(spec)[-1][1] * N.BAR        # changes from here on are past the song
    first = N.tempo_byte(k * ([120.0] + [b for t, b in tempos if t <= start])[-1])
    at = {}
    for t, bpm in tempos:
        if start < t < end:
            at[t] = N.tempo_byte(k * bpm)
    events, last = [], first
    for t in sorted(at):
        if at[t] != last:
            events.append((t, at[t]))
            last = at[t]
    return first, events


def driver_sections(spec):
    """The sections in the driver's 192-tick bars (a song at 24 ticks to a quarter fits two of
    its MIDI bars in one)."""
    per = 48 // spec.get("tpq", 48)
    out = []
    for a, b in spec["sections"]:
        assert (a - 1) % per == 0 and b % per == 0, spec["sections"]
        out.append(((a - 1) // per + 1, b // per))
    return out


# ------------------------------------------------------------------ the songs

def build(free):
    """Encode and place the four songs, and point the unused song numbers at them. `free`:
    [[start, end)] All I Want leaves (updated); the slots are added here.
    -> (upload blocks [(address, bytes)], reports)"""
    pool = [list(SLOTS[s]) for s in sorted(SLOTS)] + [list(r) for r in free]
    songs = []
    for spec in SONGS:
        tpq = spec.get("tpq", 48)
        tracks, tempos = load(os.path.join(MIDI_DIR, spec["midi"]), tpq, spec.get("grid", GRID))
        voices = arrange(spec, tracks)
        tempo, events = tempo_plan(spec, tempos)
        blobs, calls, rep = N.encode_song(spec["key"], voices, INST, driver_sections(spec), spec["loop"],
                                          tempo, MIX, events, legato=24 * tpq // 48,
                                          quiet_echo=spec.get("quiet_echo", 0),
                                          echo_voices=spec.get("echo_voices", 0x3F))
        rep.update(song=spec["song"], title=spec["title"], courses=spec["courses"], tempo=tempo,
                   tempo_events=events, bpm=round(tempo * 625 / 256 * 48 / tpq, 1),
                   midi_sections=spec["sections"])
        songs.append((blobs, calls, rep, SLOTS[spec["song"]][0]))
    mem = N.layout(songs, pool)
    for alias, target in ALIASES.items():
        mem[SONG_TABLE + 2 * alias] = SLOTS[target][0].to_bytes(2, "little")
    free[:] = [r for r in pool if r[1] > r[0]]
    return N.merge(mem), [s[2] for s in songs]


def course_bytes():
    return bytes(COURSES[c] - 8 for c in COURSE_NAMES)


def apply_courses(rom, log=print):
    """Write the course -> song table (ROM $03:9E68)."""
    assert bytes(rom[COURSE_TABLE:COURSE_TABLE + 15]) == ORIGINAL_COURSES
    rom[COURSE_TABLE:COURSE_TABLE + 15] = course_bytes()
    for league, courses in LEAGUES.items():
        songs = sorted(COURSES[c] for c in courses)
        assert songs == [8, 9, 12, 13, 16], (league, songs)
    log("courses: each league plays songs 8, 9, 12, 13 and 16 once (ROM $03:9E68)")


def apply_records(rom, log=print):
    """The records screen plays Inner Logic (song 4), and the results after each race song 7,
    not the results theme (song 5)."""
    assert bytes(rom[RECORDS_SONG - 1:RECORDS_SONG + 3]) == b"\xa9\x05\x85\x46"
    rom[RECORDS_SONG] = 4
    assert bytes(rom[RESULTS_SONG - 1:RESULTS_SONG + 3]) == b"\xa9\x05\x85\x46"
    rom[RESULTS_SONG] = RESULTS_SONG_NUMBER
    log(f"records: the records screen plays song 4, Inner Logic ($03:8274); the results "
        f"after each race song {RESULTS_SONG_NUMBER} ($00:CC41)")


def seconds(rep):
    """(intro, loop) lengths in seconds at the tempo bytes used."""
    out, tempo = [], rep["tempo"]
    for a, b in rep["sections"]:
        lo, hi = (a - 1) * N.BAR, b * N.BAR
        t, secs = lo, 0.0
        for at, byte in [e for e in rep["tempo_events"] if lo < e[0] < hi] + [(hi, None)]:
            secs += (at - t) / 48 * 60 / (tempo * 625 / 256)
            t, tempo = at, byte or tempo
        out.append(secs)
    return out


if __name__ == "__main__":
    import aiw_song
    aiw, _ = aiw_song.build()
    free = N.free_after(aiw_song.REGIONS, aiw)
    blocks, reps = build(free)
    for r in reps:
        secs = seconds(r)
        print(f"song {r['song']:2} {r['title']:18} bars {r['sections']}: {r['bytes']} bytes, "
              f"per voice {r['per_voice']}, tempo {r['tempo']} ({r['bpm']} BPM)"
              f"{' then ' + str(r['tempo_events']) if r['tempo_events'] else ''}, "
              f"{' + '.join(f'{s:.0f} s' for s in secs)}; {r['courses']}")
    print("total", sum(r["bytes"] for r in reps), "bytes in", len(blocks), "blocks;",
          "free after:", [(hex(a), e - a) for a, e in free])
    for league, courses in LEAGUES.items():
        print(f"{league:6}", ", ".join(f"{c} {COURSES[c]}" for c in courses))
