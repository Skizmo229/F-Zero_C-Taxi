# Crazy Taxi songs for the other courses: candidates

**Status (2026-11-25):** all four songs are ported, at full length. The user then asked for
each league's five races to play each song once, so the course plan below was replaced:

- Them and Us is song 9 (Big Blue, Red Canyon I, II).
- Ten in 2010 is song 12 (Sand Ocean, Port Town I, II).
- Way Down the Line is song 13 (Death Wind I, II, White Land I).
- Inner Logic is song 16 (Silence, White Land II, Fire Field).

**2026-11-30:** Inner Logic moved to the title (song 4: the title and the Expert credits; the
records screen after a league asks for 4 now, while the results after each race keep the
game's own song 5), Change the World to practice only (song 15, without bars 118-149), and
**Don't Pick It Up** (The Offspring, gerth's VGMusic MIDI) took song 16. The user picked it from
fast Offspring and Bad Religion songs with complete MIDIs in the music project's library.

The game's own themes for songs 9-17 are gone, and their sound RAM is shared. See README.md's
music section and `tools/ct_songs.py`. The rest of this file is the research as it was written
before the port. Two things in it were corrected afterwards: the Them and Us guitar note, and
$F800-$FFBF, which isn't free.

## The soundtrack

The original Crazy Taxi (arcade 1999, Dreamcast 2000) has seven licensed songs. Sources:
IMDb's soundtrack page and Giant Bomb. The "plays during" notes come from Giant Bomb.

| Band | Song | Plays during |
|---|---|---|
| The Offspring | All I Want | gameplay (already on Mute City) |
| The Offspring | Way Down the Line | gameplay |
| The Offspring | Change the World | main menu, name entry |
| Bad Religion | Ten in 2010 | gameplay |
| Bad Religion | Them and Us | gameplay |
| Bad Religion | Hear It | character select |
| Bad Religion | Inner Logic | ending credits |

The 2010 PS3/360 re-release replaced the bands' songs (Wikipedia). The PC port did too.

## How the sizes were measured

The sizes come from a scratch copy of `tools/aiw_song.py`'s pipeline. It imports the encoder
read-only and uses the same arrangement rules:

- Voice 0 is the bass, with the lowest note at each onset.
- Voices 1 and 2 are the guitar chord's two lowest notes.
- Voice 3 is the vocal's top note, with a fill track where the vocal rests.
- Voice 4 is kick, snare and toms, plus hats only where nothing else hits.

Notes are snapped to a 6-tick grid. Then come the same bar encoding and the same subroutine
factoring. On All I Want this gives 2,005 bytes, against the real build's 1,992, so the method
is within 1%.

The script is `fz_estimate.py` in the session notes folder. It needs `fz_cands.py` next to it.
Run `python fz_estimate.py [name filter] [--tidy]`.

All sizes are for the automatic arrangement. A hand arrangement (cutting repeats, evening out
the note lengths) would be smaller. Holding every note to the next one (`--tidy`) saved only
0-4%. Cutting the loop shorter saves the most.

## Ranked picks

| # | Song | MIDI (all already local) | Fit | Size (est.) | Suggested course |
|---|---|---|---|---|---|
| 1 | **Way Down the Line** | VGMusic's Crazy Taxi set, by "gerth" (Cinco `90929e4f4c`; same notes as `47dde06030`, the midiman/Lakh copy with karaoke words) | Lead vocal plus a second vocal line for the gaps. Bass. Two guitars in 3-note chords (use one). One kick/snare/tom track and one hat/ride track (drop the second). Everything is on the grid. 108 bars, 2:34. Intro bars 1-9 at 132 BPM with a slow-down; the main part is 173 BPM (tempo byte 71); bars 100-108 are a reggae-style outro on other instruments. | 2,667 B full; **2,237 B** looping bars 10-99 | Death Wind I and II (song 17, 1,626 B) |
| 2 | **Ten in 2010** | Sequence credited "1997 Mt-Ita" (Cinco `b76f60bdb1`, vg-80000 pack, filed under Crazy Taxi 2; same notes as `9739867d02`) | Clean mono lead (prog 61, doubled on a second track). Two strummed guitars: the strum spread is why 39% of notes are off the grid, and they snap back to chords. Bass. A violin line from bar 27 that can fill the vocal gaps. Drums use lots of crash (277 hits); with no cymbal sample, the crash lands on the kick, as in All I Want. 120 bars in double time at 260 BPM (tempo byte 106), 1:51; the length against the record wasn't checked. | **2,376-2,428 B** | Port Town I and II (song 12, 1,581 B) |
| 3 | **Them and Us** | The user's own `MIDI/Bad Religion — Them and Us [MIDIfind.com].mid`. Same notes as Cinco `b4ce28c800` (vg-80000, Crazy Taxi 2 folder, guitar doubled). | The cleanest file. Parts are named by player: bass, rhythm guitar, vocal, lead guitar, backing "ahs", drums. Everything is on the 16th grid, at one tempo, 155 BPM (byte 63). 110 bars, 2:49. But it's the biggest: the vocal changes bar to bar (70 different bars of 109), and the bass runs in 8ths and 16ths. The rhythm guitar plays 3-note chords throughout. | 3,845 B full; **2,801 B** for bars 1-72 | Big Blue (song 9, 2,147 B, the biggest slot) |
| 4 | **Inner Logic** | VGMusic's Crazy Taxi set, by "Fred the Necromancer" (Cinco `47e800a5f6`) | No instrument programs or track names (every track is piano), so the parts are known only by range. There is a mono, singable melody (it carries the lyric events), a bass, drums, two chord tracks (2 and 6, each playing only in some sections), and a single-note guitar riff (3). The port plays the chords where they play and the riff elsewhere; that choice needs an ear check. 150 BPM (byte 61), 120 bars, 3:13, the longest pick. It's Crazy Taxi's credits song. | 2,657-2,963 B full; **1,830 B** for bars 1-80 | Fire Field (song 16, 2,098 B, the last King League course) |

### Alternates

| # | Song | MIDI | Fit | Size (est.) |
|---|---|---|---|---|
| 5 | **Change the World** | midiman/Lakh, 3 copies with the same notes (Cinco `42c6f8bcfc`, `b45b3d4062`, `5320c1cd90`) | Clear vocal. Bass. Two guitar parts, plus copies of each shifted in time for width (left out). Two drum tracks, with a tom-heavy intro. 189 bars, 4:44, tempo 152, then 165, with a stretch at 150 (bars 118-149). Far too long as it is; it needs a cut. | 3,483-3,563 B full; **2,314 B** for bars 34-117 (all at 165) |
| 6 | **Hear It** | **No MIDI found.** It isn't in Cinco (433,000 MIDIs, including VGMusic, Lakh and midiman), and none turned up online. There are only tabs; Ultimate Guitar lists a Guitar Pro tab behind its sign-in. | It would need a transcription, as `crazy_hand/` made from the record. | none |

Also on hand for Ten in 2010: `MIDI/Bad Religion - Ten In 2010.gp4` (transcribed by Mikhail
Zazubek: lead, vocal, two guitars, bass, drums, three backing vocals) and `MIDI/Bad Religion -
10 In 2010.gp5` (two guitars, bass, drums, two vocals). They would need a GP4/GP5 reader:
`pyguitarpro` isn't installed, and the music project's `tools/gp_midi.py` reads only GP7/8.
The 1997 MIDI is enough without them.

## Where the songs go: sound RAM

### Which course plays which song

This is now decoded from the ROM, not just Mute City.

- `$00:9F0B` reads a byte from the table at ROM `$02:E129` (file 0x16129), indexed by
  league × 5 + course. The low nibble is the place and the high nibble minus 12 is the
  variant.
- `$00:9FBE` turns that into the index `$0AD8`: the place itself, or place + variant + 4 for
  places 3 and up, except place 6.
- `$00:F7E6` uses `$0AD8` to read the song number from ROM `$03:9E68` (file 0x19E68), then
  uploads song (8 + n) to `$07FE` from the 9-byte records at 0x14B00.

Every course with two or three versions comes out on one song. White Land I and II differ.

| Song | Course(s) | Data | Bytes |
|---|---|---|---|
| 8 | Mute City I, II, III | (All I Want now) | |
| 9 | Big Blue | $2974-$31D6 | 2,147 |
| 10 | Sand Ocean | $31D7-$3856 | 1,664 |
| 11 | Silence | $3857-$3BF9 | 931 |
| 12 | Port Town I, II | $A22D-$A859 | 1,581 |
| 13 | Red Canyon I, II | $A85A-$AEAE | 1,621 |
| 14 | White Land I | $AEAF-$B432 | 1,412 |
| 15 | White Land II | $B433-$BA80 | 1,614 |
| 16 | Fire Field | $BA81-$C2B2 | 2,098 |
| 17 | Death Wind I, II | $C2B3-$C90C | 1,626 |

A Mesen save state on Big Blue reads $07FE = 9, which agrees with the decode (Big Blue is
place 0, which is index 0 with value 01). To audition a replaced song, use the title menu's
SOUND TEST: tracks 07-16 are songs 8-17 (from the other session's `tools/sound_test.py`).

The rest isn't checked in Mesen: the decode assumes the usual course order (Knight: Mute City I, Big Blue,
Sand Ocean, Death Wind I, Silence; Queen: Mute City II, Port Town I, Red Canyon I, White Land I,
White Land II; King: Mute City III, Death Wind II, Port Town II, Red Canyon II, Fire Field). The
league and course RAM bytes ($90, $53) are inferred from the code. The pairs all matching is
what backs it. The practice-mode path (entries 15-23 of the `$02:E129` table) wasn't decoded.

### Room

The encoder places pieces anywhere there's room, so the budget is a pool: the replaced songs'
regions plus the free space.

- **Free and confirmed:** $CB99-$CFFF (1,127 B) and $3E66-$3FFF (410 B), 1,537 B in all.
- **Not free:** $F800-$FFBF. The driver places the echo buffer at ESA = $F8 − 8 × delay (code at
  $0E82), so it always ends at $F7FF, and every course song sets delay 5, which makes the
  buffer $D000-$F7FF. But a Mesen watch showed SPC code at $177F-$1794 writing 9-byte BRR
  blocks across all eight pages $F8xx-$FFxx, from boot through every race: about 1.9 million
  writes in two minutes. It's most likely the engine sound, built live. So the pool is the
  slots plus the 1,537 B above, and the songs had to be cut (see the status below).

For the suggested courses (Death Wind, Port Town, Big Blue, Fire Field), the replaced regions
hold 7,452 B. Adding the confirmed free space gives 8,989 B, and adding the probably-free region
gives 10,973 B.

| Set | Need |
|---|---|
| The four picks, trimmed loops (2,237 + 2,376 + 2,801 + 1,830) | 9,244 B: 255 B over the confirmed pool, so it needs $F800 or a little more trimming |
| The four picks, full length (Way Down the Line looping bars 10-99; 2,237 + 2,376 + 3,845 + 2,657) | 11,115 B: 142 B over even with $F800, so Them and Us needs a cut either way |

Other levers if it's tight:

- Give up a fifth song's data, and point that course at one of the new songs. That is one byte
  per place in the `$03:9E68` table. White Land II could play White Land I's song, for example,
  freeing 1,614 B.
- Swap Inner Logic for the Change the World cut.

## Still open

- Which four songs, and which courses. Keep Big Blue's own theme? Then Them and Us could go on
  Red Canyon, but it needs a shorter cut there.
- Whether $F800-$FFBF is really unused (Mesen memory check).
- Inner Logic's guitar track (by ear), and each song's loop point.
