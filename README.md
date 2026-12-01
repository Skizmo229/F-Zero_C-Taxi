# F-Zero C-Taxi

A quick hack of F-Zero (SNES, US): the Blue Falcon is a taxi (`taxianimation.gif`), and every
course plays one of Crazy Taxi's songs instead of its own theme, as F-Zero's own sound driver
plays them, on F-Zero's own instruments. Each league's five races play the five songs once
each: **All I Want** on its Mute City, then **Them and Us**, **Ten in 2010**, **Way Down the
Line** and **Don't Pick It Up**. The title screen, the records screen after a league and the
credits play **Inner Logic** (Crazy Taxi's own credits song), and **Change the World**
plays in practice races when it's picked.

- Play: open `out/F-Zero C-Taxi.sfc` in Mesen (or any SNES emulator).
- Share: `out/F-Zero C-Taxi.ips` patches an untouched `F-ZERO (U) [!]` ROM (512 KB, no header,
  MD5 `6f334790120e1fe1a972ff184d2cfc50`) into the same file.
  It's the one file of `out/` the repository keeps: rebuild before committing so it matches
  the source.
- Rebuild: `python tools/build.py` (needs `mido`, `numpy`, `pillow`; reads the ROM from the
  zip here, All I Want's MIDI from `C:/Projects/music/aiw/Alliwant.mid` and the other four
  from `MIDI/`).

## Screenshots

From the build in Mesen (`screenshots/`, 3x): the title, the car select, and the four taxis
from behind on Mute City I.

| | |
|---|---|
| ![Title](screenshots/1_title.png) | ![Car select](screenshots/2_car_select.png) |
| ![Axel](screenshots/3_axel_behind.png) | ![B.D. Joe](screenshots/4_bd_joe_behind.png) |
| ![Gena](screenshots/5_gena_behind.png) | ![Gus](screenshots/6_gus_behind.png) |

## Options

The title menu is GRAND PRIX / PRACTICE / **OPTIONS**, at the game's own rows. Start, A or B
on OPTIONS opens a page with three items; **B** goes back:

- **SOUND TEST nn**, with the track's name under it (below).
- **SFX VOLUME**, eight steps (below).
- **ENGINE**: left lowers the engines' pitch an octave, right raises it back, down to three
  octaves below the game's own. It starts two octaves down. The four-segment slider is full at normal pitch and loses a
  segment per octave. It applies to every car's engine (yours and the rivals', on the grid,
  in the race and on the car select) and lasts until power-off, like SFX VOLUME. Each
  change plays a second of the car select's engine rev at the new pitch (B cuts it short).

How: `tools/options.py` runs at the start of each title frame, before the menu reads the pad,
and edits that frame's presses (opening and leaving the page, no Up past SOUND TEST, no
Select), and at the end, where it puts each page's sprites in place. OPTIONS is spelled
with the title font's own letters. ENGINE borrows the (C) line's sprites, and its slider
borrows GRAND PRIX's, while the page shows. The menu's cursor keeps the game's item numbers
(0-1 on the main page, 2-4 on the options page, where item 2 is SOUND TEST instead of
OPTIONS).

SFX VOLUME and ENGINE are in the title menu's own font (GRAND PRIX's: green and white, black
outline, palette 1, and 2 while chosen, as the menu blinks), 8x16 letters. It has the letters of
GRAND PRIX, PRACTICE and SOUND TEST; F, V, L and M are drawn in its style from its E, U and N
(`sfx_volume.TITLE_GLYPHS`) in the only blank top/bottom pairs of the title's second sprite
name table (261/277, 487/503, 491/507, 495/511; the scopes use the first), uploaded each title
frame with the slider's tiles.

The text in the race HUD's font (the track's number and name) and the sliders use sprite
palettes 6 and 7 (7 when chosen), which nothing on the title uses once the menu is up: the
menu's greens with a black shadow. In the menu's own palette that font's shadow colour is
white, which gave the letters a white border.

The engines: every voice's pitch goes through one routine in the sound driver ($0A23), and
the engines are the voices playing sample $28. The driver now shifts those voices' pitch
right by the octave count, which the title sends on port 0 as $F1-$F4, as SFX VOLUME sends
its level. The preview rev is the car select's own: port 1 gets $80 plus a climbing level
each frame (the first second of the levels the car select sends), then $FE, which stops
the engine voice. Checked in Mesen: the rev plays at the new octave and stops, and at two octaves down the engines' pitch is a quarter of the
normal run's, frame for frame, on the grid and in the race, and the countdown and the music
are untouched. Not heard yet.

## Sound test

On the options page, the first line is **SOUND TEST nn**, with the track's name under it.
Pick a track with left/right, and press Start or A to play it; the page stays up, and B goes
back to the main menu (the track keeps playing). **X** steps through three views:
the menu, the menu with the background (track and sky) off for a black screen behind the
scopes, and a screen of nothing but the five scopes, full width, with the track's name
centred under them (`out/sound_test_big.png`); then back to the menu. Left/right and Start
still work on that screen; down (leaving the line) or B goes back to the menu. It takes the
place of RECORDS (the game only shows RECORDS once saved records exist), so the records
screen isn't reachable from the title any more.

The name is drawn in the race HUD's 8x16 letters (OAM entries 82-109), which has no J, Q, X
or Z. The background switch works against the title redrawing its own settings every frame:
while it's off, the NMI hook writes the main screen as sprites only and turns colour maths
off, after the game's own writes. When the game's frame runs long, its NMI takes a short path
that skips that hook but still resets the main screen, so that path is hooked too (through
the last 5 spare bytes of bank $00); without it, the black screen and the big scopes flashed
the title on those frames.

The big scopes are scaled by the hardware: each voice's trace is drawn at 32 columns x 16
levels (what the small scopes show too), 8 bits a pixel, into 40 Mode 7 tiles the title's
track never uses, at a corner of the Mode 7 map the title never shows. On that screen the NMI
hook sets Mode 7 for the whole frame with a flat matrix that stretches the corner 8x across
and 2.5x down (256 x 200), switches off the HDMA that draws the track's perspective, and
hides every sprite but the name. A race (or the title's own setup) reloads all the Mode 7
tiles, so nothing needs putting back. Details in `tools/sound_viz.py`.

While a track plays, the F-ZERO logo makes way for **five live oscilloscopes**, one per music
voice: bass (pink), guitar root (mint), guitar fifth (light green), lead (white), drums
(green), each 64x16 and redrawn 20 times a second (`out/sound_test_scopes.png`; with the
background on and off: `out/sound_test_bg.png`). The title's own theme (Inner Logic, which
plays from power-on) shows on them too once X has turned the background off or brought
up the big scopes; on the plain menu it keeps the logo. SOUND TEST starts on 04, the title's
theme, so the name matches what plays, and while X's views are up the attract demo doesn't
start. They are the
SNES's own output, not a picture of it: on request the sound driver grabs 64 samples of every
voice's DSP output in a 7 ms burst and hands them to the game through the APU ports, which
draws them into sprite tiles and uploads them in vblank. The request is the value $FE on
port 0, which the game never sends, and the driver patch hides it from the driver's own
command handling. (Port 0 has no spare bit: the first version asked with bit 6, which the
driver also takes as a sound effect, so a stray sound played over every track 20 times a
second.) Details in `tools/sound_viz.py`.
Checked in Mesen: every note of 40 s of All I Want plays right with the scopes on (the song
runs about 0.4% slow meanwhile, from the driver pausing for each capture), switching to a
course song mid-stream works, and the car select and a race afterwards are untouched.

| Track | Song | Name shown | What |
|---|---|---|---|
| 01 | 1 | RACE START | jingle as a race's screen comes up |
| 02 | 2 | COURSE INTRO | jingle on the course's title card |
| 03 | 3 | YOU LOST | jingle when a race is lost |
| 04 | 4 | INNER LOGIC | the title screen, the records screen (after a league) and the Expert credits |
| 05 | 5 | RESULTS | the game's own results theme (no screen plays it since 2026-12-01) |
| 06 | 7 | SONG 7 | the results after each race (since 2026-12-01); also started from race code ($00:B58D) |
| 07 | 8 | ALL I WANT | Mute City I, II, III |
| 08 | 9 | THEM AND US | Big Blue, Red Canyon I, II |
| 09 | 12 | TEN IN 2010 | Sand Ocean, Port Town I, II |
| 10 | 13 | WAY DOWN THE LINE | Death Wind I, II, White Land I |
| 11 | 16 | DON'T PICK IT UP | Silence, Fire Field, White Land II |
| 12 | 15 | CHANGE THE WORLD | practice races, when it's picked |

The HUD font has no apostrophe (its tile 424 is a double quote), so the apostrophe is tile
427's top half alone, a single small mark (`glyph_halves`).

Songs 8-17 are the course songs: the game uploads the number to sound RAM ($07FE) and plays
"song 6", and the sound test does the same, through the game's own upload code. Song 6 is that
slot itself, and 10, 11, 14 and 17 are left out: their song-table entries point at the
course songs. Details in `tools/sound_test.py`. Checked in
Mesen: every track reaches the driver as its song, left wraps from 01 to the last, idling on the
line doesn't start the attract demo, a Grand Prix started afterwards plays as before, and the
names and the background switch leave nothing behind on the car select or the attract demo.
The big scopes: the game keeps its frame rate (174 game frames in 180, as with the small
scopes), changing tracks there works, and the menu, the car select and a Mute City race
afterwards look as they should. Over 600 frames each of the black screen and the big scopes
(43 of them lag frames), not one showed the title; no sound-effect voice (5-7) keyed on while
the scopes ran (with the old bit-6 request, voice 5 did 150 times); and a race afterwards
plays its song on voices 0-4 and its engine and effects on 5-6.

## SFX volume

On the options page, SFX VOLUME is under SOUND TEST. It has a slider of eight steps:
- **Left/right** move the slider, which starts full. Each step plays the menu's confirm
  sound at the new level.
- **What it changes:** every sound effect (the menus' sounds, the engines, the countdown,
  the race's effects). The music isn't touched.
- **How long it lasts:** until the next power-on or reset.

The options page's rows: SOUND TEST 116, the track's name 134, SFX VOLUME 156, ENGINE 178 (each 12
lower since 2026-12-01, as the main menu's GRAND PRIX 116, PRACTICE 140 and OPTIONS 164).
(Before the options page, all of it shared the main menu and its rows were squeezed.)

`tools/sfx_volume.py` has the details:
- **Driver:** every voice-volume write goes through `$0A39`, which now scales a sound effect's
  volume by the setting. The sequencer's path (`$0A31`) leaves voices 0-4 alone, but scales
  5-7, because the engines are played by the sequencer itself, on voices 6 and 7.
- **Getting the level to the driver:** the title sends it as port 0 values `$E0`-`$F0`. The
  scopes' port-0 hook, now in this module, catches them and hides them from the driver.
- **Driver code:** 123 bytes at sound RAM `$3F80`. The build keeps the songs out of it.
- **Menu:** four items instead of three, a cursor y table, and Start on SFX VOLUME ignored.
- **The menu's blink:** `$03:81F4` read past its three-entry tables for a fourth item and
  scrambled the other sprites. It now skips item 4, and the label blinks on its own.
- **Graphics:** the HUD font has no X, so an X in its style and the slider's two segments are
  uploaded to blank sprite tiles (482/498, 483/499) by the NMI.
- **Sprites:** the label uses the small scopes' OAM entries, or the logo's (saved and put
  back) while the scopes show.
- **State:** kept at `$7E:FFF4`-. That RAM isn't cleared at power-on, so it's set up on the
  first title frame.

Checked in Mesen:
- **Layout:** the new rows and the slider look right, and moving the cursor no longer
  disturbs other sprites.
- **Driver factor:** four steps down make it 8/16.
- **A practice race at full, half and zero:** the effect voices (4 while the countdown holds
  it, 5-7) peak at 124-126, 62-63 and 0. The music's voices 0-3 are the same in all three.
- **The scopes:** with a sound test track playing, the label and slider stay up, and the
  logo's saved entries match the logo exactly.

Not checked by ear.

## Practice mode's song pick

On practice's COURSE SELECT screen, left and right pick the song the race plays: any of the
five course songs or Change the World, starting from the course's own. Its name shows under
the course's, in the screen's blue, and it plays there as a preview (the screen was silent).
The pick stays while the course changes and for the next practice races. The title screen clears it, so Grand Prix
always plays the courses' own songs. `tools/practice_music.py` (code at $13:9000, names at
$13:9400) has the details:
- **Screen:** a hook in COURSE SELECT's frame ($00:8B1D) reads left and right, draws the name
  in OAM entries 65-92, and starts the preview as the sound test does.
- **Race:** a hook where a race picks its song ($00:F7E1, the course table $03:9E68) returns
  the pick's upload stream instead of the course's.
- **Change the World:** it's song 15, which no course uses, so practice is the only place it
  plays. Inner Logic isn't in the list: it's song 4, and the driver handles sound effects
  differently while song 4 plays.
- **State:** kept at $7E:FFF0-$7E:FFF3. A first try at $7E:1F8C sat in the stack's reach and
  got overwritten.

Checked in Mesen:
- Mute City I's preview starts on its own song (All I Want).
- Five presses of right step through to Change the World (driver song 15), and left steps back.
- The pick stays on the next course, and the race plays it.
- After the title, a Grand Prix race on Mute City I plays All I Want.

Not checked: coming back to COURSE SELECT after a finished practice race (the preview should
restart then).

## Practice mode's CAB DEMO

Practice's COURSE SELECT has an eighth entry after the seven courses (down past the last, or
up from the first): **8. CAB DEMO**. It races Big Blue for the game's 5 laps with no rival,
with the traffic sedans on (practice normally has none), and the vehicle changes at each lap
line: lap 1 Axel, lap 2 B.D. Joe, lap 3 Gena, lap 4 Gus, lap 5 the bike taxi. Each has its
own tiles, colours, driver and handling. Until 2026-12-01 it was 4 laps of the taxis alone.
The time isn't saved as a Big Blue record. `tools/cab_demo.py` (code at $3E:8000) has the
details:
- **The list:** COURSE SELECT's step code ($00:8B4B down, $8B57 up) goes through CAB DEMO;
  the game sees Big Blue ($53 = 1), and the name sprites read 8. CAB DEMO. On it, the car
  is Axel's and the rival none (`$57` = 0); stepping off puts back what was picked.
- **The race:** the NMI keeps 3 traffic cars allowed (`$1060`, Grand Prix's number) and sets
  the car `$52` from the lap counter (`$0D40`), with attract_demo.py's upload for the tiles
  and the cab's colours in sprite palette 4. The car numbers aren't in the car select's
  order: B.D. Joe is 2 and Gena 1.
- **The bike on lap 5:** as a bike race starts, `$52` = 0 with the bike's flag and the hue
  routine's flag set. Then sedan.py's NMI keeps its colours, and its views, drift tiles and
  handling follow the flag. attract_demo.py's upload got a fifth entry for it: the race tiles
  and turn pieces from bank $20, the jump view from `$23:8200`, its drift tiles.
- **The upload is spread over 7 frames** (at most 768 bytes each; `attract_demo.upload_steps`).
  It used to be two: 3 KB of race tiles plus the jump view, then 1.5 KB of pieces. In a race
  the game's own NMI work comes first, and those overran vblank, so the end of each never
  reached VRAM. The bike showed the last cab's tiles 240-255 (Gus's tail lights) on its
  turns, and two drift tiles stayed Gus's (the user's report, 2026-12-01). Checked in Mesen:
  on the bike's lap every DMA's tiles in VRAM match the bike's banks, and its turns look as
  designed.
- **The laps** are the game's own 5. Before, the finish ($00:99F8) and FINAL LAP ($00:C199)
  were hooked to make it 4, and the results hid lap 5's row. The record routine ($02:C3CD)
  returns at once.

Checked in Mesen for the 4-lap version (lap counter set by hand on the opening straight,
nobody steering): the entry and its name, Big Blue's map and song, no rival, a traffic sedan
ahead, each cab in turn with its colours (its tiles in VRAM match its bank), the finish, the
results, no change to the save, and the pick back after stepping off. The 5-lap version with
the bike is built but not checked in Mesen yet (the user is testing it). Not checked: a real
drive (the traffic, the handling changing mid-race, the lap times).

## The music

Every course plays one of Crazy Taxi's songs (the original game's licensed songs), arranged
from fan MIDIs for the five voices a course song gets (the engine and sound effects keep
5-7). Each league's five races play the five songs once each:

| League | All I Want | Them and Us | Ten in 2010 | Way Down the Line | Don't Pick It Up |
|---|---|---|---|---|---|
| Knight | Mute City I | Big Blue | Sand Ocean | Death Wind I | Silence |
| Queen | Mute City II | Red Canyon I | Port Town I | White Land I | White Land II |
| King | Mute City III | Red Canyon II | Port Town II | Death Wind II | Fire Field |

| Song | Number | MIDI | Length | Tempo (BPM) |
|---|---|---|---|---|
| All I Want (The Offspring) | 8 | Sam Beddoes's (the music project's) | 81 bars, 1:48 | 181 |
| Them and Us (Bad Religion) | 9 | from MIDIfind (`MIDI/`) | 109 bars, 2:50 | 154 |
| Ten in 2010 (Bad Religion) | 12 | credited "1997 Mt-Ita" (`MIDI/`) | bars 3-120, 1:49 | 259, written in double time |
| Way Down the Line (The Offspring) | 13 | gerth's, VGMusic (`MIDI/`) | bars 14-108, 2:12 | 173 |
| Don't Pick It Up (The Offspring) | 16 | gerth's, VGMusic (`MIDI/`) | bars 2-77, 1:44 | 176 |
| Inner Logic (Bad Religion): the title, records and credits | 4 | Fred the Necromancer's, VGMusic (`MIDI/`) | bars 3-120, 3:10 | 149 |
| Change the World (The Offspring): practice races, picked | 15 | Denis Zalevsky's (`MIDI/`) | bars 2-117 and 150-186, 3:46 | 151, 166 from bar 34 |

Every song plays whole (Way Down the Line without its slow intro, Ten in 2010 without its two
silent bars, Inner Logic without the guitar's two-bar intro before the band comes in, Don't
Pick It Up without its last two bars, the final chords slowing to 143 and 90 BPM) and loops
back to its start. Which course plays which song is the game's own table at ROM $03:9E68, one
byte per course (how a league and course become its index is in `songs/CANDIDATES.md`).
`tools/ct_songs.py` rewrites it. The game's own course themes are gone, to make room.

**The title, records and credits (since 2026-11-30).** Inner Logic replaces the title theme
as song 4, so the title screen and the Expert credits (the places the game starts song 4,
found by watching the driver's song number in Mesen through a forced race finish and both
endings) play it with no code change. The records screen (after a league; the title's RECORDS
item is the sound test now) started song 5, the game's own results theme. Its setup's
`LDA #$05 / STA $46` at `$03:8274` now asks for 4 (`ct_songs.apply_records`). The results
screen after every race asks for song 5 every frame too (`$00:CC41`). Since 2026-12-01 it asks
for song 7, the sound test's SONG 7 (number 06), at the user's request. Checked in Mesen
through a race's finish: the driver plays song 7 on the results, with no engine or effect
voices.
Inner Logic's data starts at the old title theme's address ($3CC0, which the song table
already points at) and spills into the pool. It stays song 4 on purpose: the driver handles sound effects differently while songs 0, 4 or 5 play
(the menus' songs, $1613). It is the first song after power-on, so it starts with echo off for
a beat (`quiet_echo`, below). The Master ending's flyover plays no music (song 0), as in the
original. Song 7 (1,086 bytes at $1FFA; the results' song now) is untouched. 440 bytes of sound RAM are
still free.

**Change the World** was the title's song until then. It's song 15 now, which no course plays,
so it plays only in practice races, when it's picked. To make room for Don't Pick It Up
next to the results theme, it leaves out bars 118-149 (the intro's groove and riff again, at
150 BPM): the bar-117 chorus goes straight on to bar 150, and a pass is 3:46, not 4:37. Its
drums differ from the other songs'. The intro's tom groove (bars 2-32) is written from the record (the user's
copy of Crazy Taxi's main-menu music), not the MIDI: kick on the beats, toms stepping down on
the off-beats (high-mid-floor, then mid-floor; `groove` in its entry), its toms pitched like
the record's (about 178, 122 and 104 Hz; see the drums row below). The higher toms win over a kick on the
same beat. The drum voice is left out of the echo (`echo_voices`): in the drums-only intro its
80 ms repeat doubled every hit.

**The pop at power-on.** The title's song is the first after power-on, when the 10 KB echo
buffer at $D000 still holds whatever sound RAM powered up with. The old title theme turned
echo on at volume 0, which cleared that out silently; with the course songs' echo volume ($28)
it came out as a loud pop on the first beat (found with Change the World as the title song, in
a Mesen power-on recording). So the title's song starts with echo volume 0 and turns it up one
beat in (`quiet_echo`).

The voices, the same in all seven songs:

| Voice | Part | F-Zero instrument |
|---|---|---|
| 0 | Bass | Fretless bass |
| 1, 2 | The rhythm guitar's power chords, root and fifth | Guitar |
| 3 | The vocal line, with a fill part in its gaps | Synth brass |
| 4 | Drums: kick, snare, toms; crash/splash fall on the kick they land with; hats only where nothing else hits | Kick, snare, tom (driver notes 20-31 by General MIDI tom key, `nspc_song.TOM_NOTES`: F-Zero's tom is a short attack and a held sine an octave above the other instruments' tuning, so these are where F-Zero's own songs play it; notes 34-40 before 2026-11-25 sounded an octave high, a synth "boop") |

- **All I Want:** bass ch 1, the upper guitar (ch 3), the vocal (ch 5) with the verses' echo
  answers (ch 7). Left out: the lower guitar (it doubles the bass) and the third guitar (bar 14
  on).
- **Them and Us:** the MIDI's parts are named for the band. Jay Bentley's bass, Greg Hetson's
  chords and Greg Graffin's vocal, with Brian Baker's lead guitar and the backing "ahs" in the
  vocal's gaps.
- **Ten in 2010:** the vocal, an octave down (the MIDI writes it an octave up), with these in
  its gaps: the violin line, the intro's electric piano, and the guitar solo (track 3, bars
  61-80). Of the strummed guitars, track 2's, snapped back into chords. The MIDI is in double
  time, so it's encoded at half the driver's usual resolution (24 ticks to its quarter, tempo
  byte 53). At the usual resolution the driver had to tick 207 times a second and fell behind:
  up to 7% slow and uneven in the sound test and in Grand Prix races.
- **Way Down the Line:** the slow intro (bars 1-9, at 132 BPM with a slow-down) is left out,
  and so are the next four bars (Guit1's riff alone in 10-12, the band's first bar 13), so
  the song starts at bar 14 on Guit2's chords (Guit1 doubles them), then the reggae outro's
  chords; the outro's lead goes on the vocal voice.
  The vocal is an octave down, with the second vocal line in its gaps. The hats/ride track
  plays only where the kit track has nothing.
- **Inner Logic:** the MIDI has no instrument names or programs. The guitar voices play the
  chord tracks (2 and 6) where they play and the single-note riff (track 3) elsewhere.
- **Don't Pick It Up** (since 2026-11-30, in Inner Logic's place on the courses; picked by the
  user from fast Offspring and Bad Religion songs with complete MIDIs in the music project's
  library: Crazy Taxi 2's Walla Walla has only instrumental MIDIs, and Crazy Taxi 3's Bad
  Religion songs none). Guit2's chords throughout; the vocal an octave down, with Voc2 and
  Guit1's intro line (its arpeggios and octave line, bars 2-16) in its gaps. It's 1,214 bytes,
  the smallest song: its sections repeat bar for bar.

**No wind on Death Wind.** The sound driver plays Death Wind's wind on voices 3 and 4 whenever
song 17 plays (code at $0A40: `cmp $04,#$11`); the original Death Wind music used only voices
0-2. So Way Down the Line is song 13 rather than 17, and no course plays song 17: Death Wind
has no wind any more. Pointing the Death Wind courses back at song 17 would bring the wind
back, and the wind would take the vocal and drums.

Not by ear yet: the mix (`MIX` in `tools/aiw_song.py`, shared by all seven songs, set from the
samples' levels), the vocals' octave, Inner Logic's guitar parts, Don't Pick It Up as a whole.

Checked:
- `tools/verify_songs.py` plays all seven songs from the built ROM's sound RAM through the
  music project's N-SPC interpreter. Each matches its arrangement note for note (time, note,
  instrument), over the first pass and once more round the loop. It also checks that song 5
  and every song number 8-17 point at the right song, and that the course table gives each
  league each song once.
- In Mesen (2026-11-30): the sound test's names (04 INNER LOGIC, 05 RESULTS, 11 DON'T PICK IT
  UP, 12 CHANGE THE WORLD, and right from 12 wraps to 01), and practice's pick stepping to
  CHANGE THE WORLD. Watching the driver's song number: the results screen after a race plays
  song 5 (the game's theme), and the records screen after the (forced) Master ending plays
  song 4. Not yet: the new songs heard in a race.
- In Mesen, a race on each of the 15 courses (Grand Prix, with the league and course bytes
  set as the course setup starts) plays the song the table says, with $07FE right at race
  start. Every key-on of the song while it plays is the right sample and note, in order,
  within 0.9 frames. That's 18-30 s per race, until the waiting car is ranked out.
- Through the sound test, every key-on of two full passes of each new song is the right
  sample and note, in order (5,400-9,300 key-ons per song). Timing is within 1.9 frames,
  except Way Down the Line, within 3.7. That's probably the scopes' captures pausing the
  driver, since in races the same song keeps within 0.9.
- Nothing writes to the song data in sound RAM after boot (watched through every test).
- All I Want's encoded bytes are unchanged by the shared encoder.

How it's put in: F-Zero uploads the whole sound RAM once at boot from one stream at $01:8000.

| Region | Bytes | Was |
|---|---|---|
| $2438-$2973 | 1,340 | song 8 (Mute City) |
| $2974-$3BF9 | 4,742 | songs 9-11 (Big Blue, Sand Ocean, Silence) |
| $A22D-$C90C | 9,952 | songs 12-17 (Port Town, Red Canyon, White Land I, II, Fire Field, Death Wind) |
| $C90D-$CFFF, $3E66-$3FFF | 2,189 | unused by the game |
| $3CC0-$3E65 | 422 | song 4 (the title theme) |

The seven songs fill all but 440 of those 18,645 bytes. Repeated bars and phrases are
subroutines. The new songs' playlists sit where songs 4, 9, 12, 13, 15 and 16 already pointed,
and the song table's entries for 10, 11, 14 and 17, which no course plays now, point at 12,
16, 13 and 13. So no entry points at overwritten data.

$F800-$FFBF, above the echo buffer, looks free but isn't: the driver writes the engine's sound
there all the time.

The stream couldn't grow in place, so the ROM is expanded (to 1 MB then; it's 2 MB now, for the bike taxi) and the stream copied to
$10:8000, with the boot code's bank byte (file $780D) pointed there. The songs' bytes are
written into the stream's own blocks where those cover the same sound RAM. The one stretch no
block covers ($C90D-$CB98) is appended. That keeps the stream at 50 KB.

## The taxi

The taxi is Crazy Taxi's Cadillac (Axel's cab), from the game's own model: `tools/ct_models.py
turntable` renders it turning through 360 degrees in 101 frames (`cadillac_turntable.png`),
from a low, close camera like F-Zero's race camera and lit from above and in front, and
`tools/taxi_gfx.py` cuts every sprite below out of those frames. Axel drives it (green hair,
red-and-gold shirt; palette entry 9 is his green). The game's characters are loose body parts
with no skeleton in the data, so `ct_models.py` seats him by hand (hips on the seat, hands on
the steering wheel), drawn 1.2x size in the sprites so he's more than a couple of pixels.

In races he's a 16x16 sprite of his own, so he stays in the left seat both ways: the game
draws right turns as the left-turn poses flipped by the hardware, which would put a driver
drawn into them in the right-hand seat. The race poses are drawn without him (turntable
frames 103-107), and after the game draws the player's car each frame (`$00:F34C`), a
routine in bank `$12` puts him in OAM slot 60, in front of the car. It places him relative to
the car's first sprite, by a 13-entry table indexed by turn state. He has three looks, cut
from where he shows in the turntable (frames 108-116): straight behind, turning left (near
side) and turning right (far side). They use tiles 160, 192 and 206, freed from the game's
old straight pose. He only takes slot 60 when it's hidden or already his, because the game's
effects (48-63) can use it. He's hidden when the car's first sprite isn't a race pose's (the
jump view, an explosion). The NMI hook in `sound_viz.py` hides him after each OAM upload, so
he also goes on frames when the game doesn't run the car routine.

The game's straight-behind pose mirrors the car's left third onto its right, so the pose
table's straight entries now use the first lean step's tiles, drawn from the straight-behind
frame. The car leans in two steps instead of three (the first was 3.6 degrees). The
turntable turns the nose left from frame 37 up, like the old GIF (an earlier render had it
backwards, which mirrored every turned view). The centre column's top tile (the roof and
light bar) isn't part of a pose's entry. The game picked it by a lean counter that lags
behind the pose, so after a turn the straight body wore lean 3's roof for about half a
second (a doubled light bar). The routine at `$00:F6BA` now jumps to bank `$12` and picks
the roof that belongs to the pose (`write_centre_top` in `taxi_gfx.py`).

The airborne jump view, which the game keeps as one mirrored half, has him on the centre line
instead (the turntable's extra frame 101). The HUD's lives icon, also a mirrored half, has no
driver at all (at 16x16 he was only a dark smudge; the user's pick). (Before, the source was
`taxianimation.gif`; `SOURCE = "gif"` in `taxi_gfx.py` goes back to it.)

- The player's car in races: every pose the game has for it (straight, three lean steps, hard
  turn, L/R drift, and the slide when braking or banking hard into a turn, which is wider than
  the others), from the turntable's frames 37-45. Turning right is the left poses mirrored
  by the hardware. The game loads this pose list at race start (ROM $17C70-$17D10).
- The airborne view off a jump plate: not one of the poses above but its own picture, one per
  car at ROM $0E:E200 (the Blue Falcon's first), uploaded at race start. Now the taxi from
  behind.
- Its tail lights use the palette entry the game pulses red for the Blue Falcon's engines (the
  turntable draws their lenses in a marker colour, so only they get it, not the red seats).
- The Blue Falcon's engine flames are tyre smoke: dark grey puffs at the rear tyres, drawn
  under the car (and over the road's shadow). They follow every turn pose: the game picked
  the flame positions through a table that gives the lean steps the straight positions, so
  a small routine at $13:8A00 looks them up by the turn state ($DD) and the car directly, in
  a table of 13 per car (straight, three lean steps, hard turn, slide and drift, each way)
  at $13:8800, each entry at that pose's rear corners. Their colours are palette 1's 12-14, which only
  the flames use (12 was the speed-dependent heat colour, now a fixed grey); their sprites
  moved from OAM slots 60-63, ahead of the car's, to 124-127, after it. Those slots were the
  third rival shadow of each frame (never seen in Mesen in 5900 frames of racing), so two of
  the six shadowed cars (the game's car slots 10 and 12) no longer get a shadow. Each F-Zero
  car placed its flames with its own routine (four, three, four from another table, two), picked
  from `$00:BE96`: all four entries now point at the Blue Falcon's, which reads each car's smoke
  table. The game hides the flames once when the player finishes or loses (`$00:9A2E`,
  `$00:9B46`, high-table byte `$040F`); those now hide the smoke's slots (`$041F`).
- The driver sprite (slot 60) is only shown while the car's own sprites are uploaded: the NMI
  uploads machine buffers only for the first `$4A / 2` machines of the depth-sorted list at
  `$0DA0`, and after the finish the player's car drops out of it (that's how the game hides
  the car while the camera follows a CPU car), so the driver routine checks that list too.
- The rotating car on the car-select screen, the highlighted icon in the car list, the lives
  icon in the race HUD, and the taxi as a rival when you drive another car: the two
  full-size sets of 13 angles, and the far views (`SMALL_VIEWS` in `taxi_gfx.py`): 13 angles
  at 40x24, 7 at 32x24, 5 at 24x16, 3 at 16x16, then one 16x8 and two 8x8. The far views are
  drawn by sprite layouts in bank 0 (`$00:FAF1` points at them by distance class; 2 bytes of
  size bits, then dx (16 bits), dy, tile, attributes per sprite, ending `$80 $00`), some with
  overlapping 16x16 sprites or a mirrored half, so each view's tiles are cut from a taxi
  picture of the layout's size. The lives icon is the 16x16 side view's slot (view 52), so
  that one far view shows the taxi from behind. `out/far_views.png` shows them (Mesen
  renders of the ROM's tiles through the game's layouts; not yet seen at range in a race).
- The driver sits in the left seat in every rival and car-select view. Two things in the
  game had put him elsewhere. Views turned right (the car-select spin's second half, rivals
  turning right) are the left ones flipped by the hardware, which moved him to the right seat.
  Dead behind and dead ahead were half a car mirrored by their sprite layout (the views marked
  in the bitmap at `$00:F330`), so he had to sit in the middle. Now:
  - the taxis skip that bitmap test (`$00:F2A9` jumps to `$13:8D20`; `$00` is 0 for them, 3 for
    the generic cars, which keep their mirrored ends) and are drawn whole with the side
    views' layouts;
  - each car's views live in two banks of their own at new offsets (the shared tables at
    `$02:FDCB`/`$02:FEB3` rewritten, since whole end views don't fit their old slots): `$18`-`$1B`
    as seen, `$14`-`$17` turned right and stored mirrored, so the hardware flip shows him on
    the left;
  - the rival routine's bank load (`$00:F2EE`, car + 8) jumps to `$13:8D00`, which picks one
    of the two by the flip flag `$24`.
- The car-select spin keeps the car's size as it turns. It goes all the way round with views
  0-12 (and their flipped twins), which as the rivals' views each fill their 48x32 box: a long
  taxi was drawn twice as big from behind or ahead as from the side. The spin has views of its
  own, all cut from one turntable area (the union of the car's boxes over the spin's angles,
  `taxi_gfx.spin_box`) at one scale (the side view fits, stretched up 1.3x as the side views
  were; `taxi_gfx.spin_rgba`), so the car turns in place: set on each view's lowest pixel
  (the near bumper from behind, the wheels from the side) it bobbed. In the taxis' menu banks: `$2E`-`$31` as
  seen, `$32`-`$35` turned right and mirrored (copies of the view banks with views 0-12
  redrawn). The view-bank routine (`sedan.py`'s, in front of `$13:8D00`) picks them on the
  menus (`$54` = 1); in a race (`$54` = 2) the rivals keep theirs. The extra cars have menu
  banks of their own too (the sedan `$36`/`$37`, the bike `$38`/`$39`, Bie-Bar `$3A`/`$3B`,
  Dinitial `$3C`/`$3D`; `menu_banks` in `taxi_gfx.EXTRA_CARS`).
- At the finish the camera pulls away and the game draws the player's car with the rivals'
  routine, from the views. An extra car's views were only picked on the menus, so after the
  finish it showed as Axel's Cadillac (the car it rides on) in its own colours. The view-bank
  routine now also gives an extra car's views (its view banks, drawn as the rivals' are) to
  the player's own machine in a race: car 0 (`$1131,X`), which with an extra car chosen is
  never a rival (they're the other three taxis).
  The views in the car's own bank stay for the list icons and the lives icon, which read them
  directly. The jump view is still a mirrored half with him centred; the lives icon has no
  driver.
- Palette 4 (ROM $7CD80) is the taxi's colours, matched entry by entry to the Blue Falcon's.

- The car-select header reads AXEL, in green (the box around the stats shares those colours).
  The other three headers are the drivers' names too (see below).

- The car list's icon when another car is highlighted, and practice mode's rival-list icon
  (background tiles made from two of the rival views, in the menu's darker copy of the
  palette at ROM $76180).

Not changed: the stats (engine "BF-2001", etc.).

`out/taxi_sprites.png` shows every sprite drawn (`python tools/taxi_gfx.py` remakes it);
`out/cadillac_ingame.png` is the car select, a race and the taxi as a rival, in Mesen.

### All four cars

The other three F-Zero cars are Crazy Taxi's other taxis, each with its driver, done the same
way as the Cadillac (everything above applies to each):

| In the car list | Becomes | Driver | Turntable |
|---|---|---|---|
| Blue Falcon | Cadillac | Axel | `cadillac_turntable.png` |
| Golden Fox | Impala | B.D. Joe (cap, sunglasses, navy jacket) | `impala_turntable.png` |
| Wild Goose | Mustang | Gena (red hair, leopard top) | `mustang_turntable.png` |
| Fire Stingray | Mercury | Gus (camo shirt) | `mercury_turntable.png` |

`python tools/ct_models.py turntable impala mustang mercury` renders them. The drivers come
from the exe's table of driver parts (0xFB39D0), seated against each car's steering wheel.

F-Zero picks everything of a car by its index `$52` (0 Blue Falcon, 1 Wild Goose, 2 Golden
Fox, 3 Fire Stingray). The index chooses:
- sprite bank `$08` + c: race tiles at `$F000`, pieces at `$FC00`-`$FFFF`, rival and
  car-select views, list icons and the lives icon;
- sprite palette 4 + c (ROM `$7CD80` + `$20`c, the menu's copy at `$76180` + `$20`c);
- the jump view at `$0E:E200` + `$180`c.

The pose table is shared, since all four use the same tile numbers. The other three
palettes are fitted to their taxis: 14 colours by k-means over the poses, views and driver,
laid on the car's original entries darkest to darkest. Entry 7 is the tail lights in all
four, because the game pulses entry 7 of every car's palette.

Three things in the game were per car and had to be evened out:
- **Drift tiles.** The Blue Falcon's and Golden Fox's came from bytes that are also the Wild
  Goose's and Fire Stingray's own pieces, and the odd cars had none. The loader at
  `$00:D265` now jumps to `$13:8B00`, which uploads each car's from its own `$200` bytes at
  `$13:8000`. All four use the Blue Falcon's drift entry (`$02:FC4C`).
- **Race-start setup** (`$00:D71D`). The Wild Goose and Fire Stingray took an alternate pose
  table with their own sprite counts, and only the even cars got the hard turn's 8x8 pieces.
  Three loads there now read car 0 instead of `$52`, but the palette still comes from `$52`.
- **Smoke and driver positions.** These are tables per car in bank `$13`: smoke at `$8800`,
  driver at `$8C00`.

The car-select headers read the drivers' names: AXEL, BD JOE, GENA, GUS (`tools/taxi_name.py`;
the header font has no full stop, hence BD). Each name is padded to the old name's width in the
car's own header stream, so nothing after it moves, and centred over the stats box. Colours
(table at ROM `$18901`, three per car): AXEL green, BD JOE blue, GENA red, GUS yellow (the
green, blue and yellow are F-Zero's own, the red is new).

Not changed: the stats (engine, power, speed, weight).

### The generic cars

The generic F-Zero machines (the many cars that aren't one of the four) are Crazy Taxi's
traffic sedan now, in red, blue or white (`out/generic_cars.png`: one in a race, then the
13 near angles in each colour).

- **The model.** The exe has a record per traffic car (from `0x19AEF0`, `0xA8` bytes apart):
  body, light pieces, one wheel-pair model and the two axle positions. The sedan is body 184,
  tail lights 186/187, wheels 190 (`ct_models.TRAFFIC`). Its paint isn't in the files: the
  body textures are decal alpha, blending over a colour the game picks per car, so
  `ct_models.render` takes a `paint` and the turntable (`sedan_turntable.png`,
  `python tools/ct_models.py turntable sedan`) paints it in a marker colour.
- **Their views.** Numbered like the rivals' (the same distance and angle lookup), with their
  own tables (`$02:FE3F` offsets, `$02:FEEC` sizes), sprite layouts (`$00:FAF1` entries 27 and
  45 on) and dead-behind/ahead as mirrored halves. They're read from WRAM `$7E:2000`-`$77A0`,
  which the boot fills from 3-bit-per-pixel tiles (`$03:9680`, list at `$03:96DC`):
  `$0D:D100`, `$0D:E8A0` and `$02:CE00`. `write_drones` in `taxi_gfx.py` cuts each view from the
  sedan at its layout's size and writes it back in 3bpp.
- **Colours.** 3bpp is 8 colours: entries 0-7 of sprite palettes 0-2 (ROM `$7CD00`), one per
  car. In a Mesen survey of a race, entries 1-3 are also the race text (black, white, its
  colour) and palette 2's entry 7 an effect; 4-6 were only the generic cars'. Those three
  are now each palette's paint (lit, shaded) and glass; black, white and the amber 7 (tail
  lights) stay as they were.
- Not checked: palette 2 (white) didn't come up on Mute City I, and the sedan wasn't seen
  close up in every colour.

### Crazy Taxi's own taxis

`tools/ct_models.py` reads the four taxis out of the Steam release of Crazy Taxi (its
`data_little/polDC0.bin` and `texDC0.bin`, Dreamcast data; the format is in the docstring)
and exports each with its wheels and tail lights as OBJ + MTL + PNG textures to
`out/ct_models/<car>/` (the Cadillac with Axel at the wheel; `python tools/ct_models.py export`; `<car>_braking.obj` has the brake
lights on). By the names in the game's car records, in driver order: `cadillac` (model 2),
`impala` (24), `mustang` (44), `mercury` (30). `python tools/ct_models.py preview` draws
`out/ct_models/taxis.png`. All four are in the hack (above).

## The title screen

**C-TAXI** (`c-taxi.png`) sits under F-ZERO, in yellow (a pale yellow to orange gradient top
to bottom, as F-ZERO's pink runs to purple, with a dark outline like F-ZERO's). It fills the
24 lines between the logo and GRAND PRIX: 100 x 24 pixels, drawn 1.3x wider than the PNG
(squeezed to that height at its own proportions, the T, A, X and I run together), with the
dash half as long as the PNG's (its middle columns cut out, `DASH_CUT`). It's up to 14
16x16 sprites (OAM entries 110-123) in sprite palette 3, which the title leaves empty, using
the player car's sprite tiles (from 160), which the title doesn't use and every race start
uploads again. The attract demo doesn't: it used the tiles boot left there, so its taxi
came out as a jumble of logo pieces. Its start now has the NMI upload the car's 3 KB again
(`tools/attract_demo.py`). The sound test's small scopes use the same tiles, so the logo hides with
F-ZERO while they're up and is uploaded again from ROM ($12:D000) when F-ZERO comes back.
`python tools/ctaxi_logo.py` draws it to `out/ctaxi_logo.png`; the title in Mesen:
`out/title_screen.png`. Checked in Mesen: it shows
from the menu's first frames, hides under both kinds of scope and comes back, the title
after the attract demo has it, and the car select, the attract demo and a race are as
before.

**The attract demo is silent apart from the music.** At its start the NMI sends SFX VOLUME's
"silent" value to the sound driver (four frames, with the title's song command in between),
and back on the title the menu sends the player's own level again. Checked in Mesen with the
slider at 6 of 8: the driver's factor is 0 through the demo (no effect voice above 0) and
12/16 again on the title; the taxi is drawn right through the demo, and the logo is back
afterwards.

**Each time the demo plays, it's a different taxi**, in the car select's order: Axel, B.D. Joe,
Gena, Gus, then Axel again. The demo replays a recorded run that only works with the first
car's handling (with another car's, it crashes early and the demo stops), so the car the game
drives stays the first one and only its looks change: the race tiles and the jump view, sprite
palette 4, and the driver's and smoke's placement (the routines for those ask the demo's car
while it runs). Checked in Mesen: four demos in a row show the four taxis on the identical
run, and a Grand Prix with Axel after B.D. Joe's demo has Axel's colours.

The turns used to show Axel's taxi: the turn and slide poses use small pieces outside the
main block (the car bank's 2- and 6-tile pieces at $FC00-$FF40, and the drift's tiles at
$13:8000), which the demo never uploaded, so the ones boot left (Axel's) stayed. The demo's
NMI now uploads them for its car on the frame after the main block (two steps, so one
vblank isn't overloaded), and the sedan's drift hook asks the demo's car too. Checked in
Mesen: in B.D. Joe's and Gus's demos every one of those tiles matches a real race with them.

## The unlockable sedan: R-Bow Rider

A fifth car, the R-Bow Rider: Crazy Taxi's traffic sedan, its paint going through every hue
(48 steps, about 2.4 s a round). (The code and these notes call it the sedan.) It drives with the average of the four taxis' handling (see "The sedan's
stats" below).

**Unlocking it:**
- **Win the Master class in all three leagues.** Each league's Master ending is now recorded
  in the save (a byte the game never used, with its complement to tell it from a new save's
  garbage), so this lasts.
- **Or, on the title menu, press L R L R L R.** The menu's confirm sound answers. This lasts
  until power-off and doesn't touch the save. Since 2026-12-01 the cheat also unlocks the
  MASTER class in every league. The league menu's class row normally ends at EXPERT unless
  the game's own unlock has the league's bits (`$7F:49FA`, masked by `$03:9C0D` + league).
  The code that sets the row's last class (`$03:87E7`) now jumps to `sedan.py`'s `classmax`,
  which allows MASTER with the cheat too. Checked in Mesen with the game's unlock forced
  off: Down on the class row stops at EXPERT without the cheat and reaches MASTER with it.

**Where it shows:** once unlocked, the car select's second page (four cars a page: Down from
Gus) has the bike taxi, Bie-Bar, Dinitial and the sedan, in that order (the sedan is always the last
car); its panel reads R-BOW RIDER (the header font has no hyphen: it's a tile pair of its
own, BG `$1BF` over `$1CF`, an E's top bar), with the averaged stats and
acceleration curve (Axel's engine unit line), and its header box and the dim icon cycle colours too. In the race it's the sedan from every angle,
including the jump view, the drift, the lives icon and the car-select spin.

**How:** `tools/sedan.py`. In short, the game's car index stays Axel's and a flag says it's
the sedan; the race start's tile, lives icon, jump view and drift uploads read the flag; the
car select's second page is ready-made screens built from the game's own maps, swapped into
the fourth row's screen while a second-page row is chosen (and the game's own put back for
the first page); the hue is
palette 4 rewritten every 3 frames in the NMI.

The sedan's pictures come from a fresh render of the model. The renderer used to ignore the
Dreamcast texture flags that mirror or clamp a texture past its edge, and the sedan's body
texture is mirrored, so one half of the car was drawn from the wrong part of the texture
(the back with the front's headlights). That's fixed (`ct_models._wrap`), and the traffic
sedans, made from the same render, are fixed with it. The four taxis' turntables were
re-rendered with the fix too: Axel's Cadillac lost a black crack down the middle of its
trunk; the other three hardly changed (their fitted palettes shift a shade).

Checked in Mesen:
- **Locked:** the car select is the original four rows.
- **The cheat, and the saved flag:** each gives the second page, the sedan's row and spin,
  SEDAN on the league screen, and the sedan in a Grand Prix race and in practice (rival
  select, course select, race).
- **The Master ending** (forced, on the Knight league) writes the league's bit.
- **The race:** the sedan's paint cycles, the game's damage flash still shows, and the jump
  view in VRAM is the sedan's.

**Its colour follows its speed:** in a race the hue moves by the car's speed / 8 each frame
(in 1/256ths of a step), about a turn a second at top speed, and stands still when the car
does. On the car select it cycles steadily.

**The traffic gets the sedan's colours** (not cycling): the generic cars take one of sprite
palettes 0-2 each, so three colours are on the track at once; each race start picks a hue
from the frame counter and the three palettes take it and the hues a third and two thirds of
the way round. Checked in Mesen: the palettes hold through a race and differ between races.
Not seen on an actual traffic car in Mesen (none came close in the runs).

**The three colours take turns.** The game spawns the generic cars as the race goes, into
whatever machine slot is free, and gave each the low bit of a countdown (`$10BE`) as its
palette: 0, 1, 0, 1, so mostly two colours, every other car alike (palette 2 only came with an
occasional kind of car, `$00:E1BE`; 3 is another kind's). Its two spawn paths (`$00:E090`,
`$E19C`: ASL, STA `$0C41,X`, the machine's palette) now call `sedan.py`'s `trafpal`, which
gives a generic car the next of 0, 1, 2 from a counter of its own (`$7E:FFC3`), so consecutive
cars never match and a colour comes back every third car. Three palettes is the limit (the
cars are 3 bits a pixel, palette 3 is in use in a race and 4-7 are the four racers'). The rival
taxis' respawns use the same store with their own palettes (4-7), which are kept. Checked in
Mesen: a Knight league race's spawns took 0, 1, 2, 0, 1, 2, and the rival taxis kept 5-7.

**The endings and the records:** the Master ending flies the sedan from above, paint
cycling, and signs off FROM ALL FOUR DRIVERS. The Expert credits show it on the left. Its
best times show a red sedan on the Records screen (see "The endings and the records" below).

### The sedan's stats

Every handling value is the four taxis' average, rounded half up (`tools/sedan_stats.py`; the
table is in its docstring): top speed (2244, between Axel's 2240 and Gena's 2256), the top
speed lost on low power, power lost per kind of hit, pit recharge, steering, cornering,
slide, the push given and taken in a bump, and both speed curves (acceleration averaged step
by step). Values the four share are left alone. The panel shows the panels' own numbers
averaged: 3405 PS, 459 km/h (458.75), 1465 kg, and the four drawn curves averaged column by
column (smoothed). `out/sedan_stats_compare.png` has all five panels.

How: the game reads these from small per-car tables in bank $00 by the car number; each read
whose four values differ now goes through a routine that gives the game's own value, or the
average when the sedan flag is set. The curves' readers use copies in bank $13 with a fifth,
averaged row. The sedan's panel needs 23 new tiles; they take tile numbers only Gus's panel
uses (the sedan's panel takes Gus's screen), uploaded with the panel swap and Gus's put back
with his.

Checked in Mesen: the four taxis' speed, power and curve offsets in a straight run match the
original game's frame for frame (B.D. Joe's run had one extra lag frame near the start, then
the same values); the sedan's acceleration sits between the four; the sedan's panel, Gus's
panel after it, and back again. Not checked by hand: the feel in a real race.

## The Master ending's flyover

After the Master class, the ending flies your car over the course, seen from above. It now
shows the taxi you drove, or the sedan, each drawn from above (`out/flyover_ingame.png`: Axel,
B.D. Joe, Gena, Gus and the sedan in Mesen; `out/flyover_views.png`: the five sprites).

**What was wrong:** the ending saves the car in `$0F51` and sets `$52` to 0 (`$03:9CB2`),
then draws a 16x24 sprite (three 8x8 tiles and their mirror) from sprite tile 256 + 3 x car,
in palette 4 + car (`$00:F4E9`). The original game kept the four machines' overhead pictures
there: car 0's and 1's in the car bank's pieces at `$FD40` (uploaded at the race start), cars
2's and 3's left from the boot. The hack draws the taxis' slide pose into those pieces, so
Axel and the sedan flew as a piece of the slide pose, and the other three as the Golden Fox
or Fire Stingray seen from above, in a taxi's colours.

**How:** `tools/flyover.py`. Each car is rendered straight down from the Crazy Taxi model,
without the driver (`python tools/flyover.py render` -> `overhead_views.png`, which the build
reads), squeezed to 12x24 (the length by 1.5) and drawn in the car's own palette; the sedan in
its paint shades, so it cycles as in a race. During the flyover the NMI uploads the driven
car's three tiles (96 bytes, at `$23:C000` after the code) to where the game looks, every
frame. The flyover is told apart by `$54` = 2, `$58` = 1 and a flag (`$7E:FFDD`) that the
Master ending's start sets and the car select and the title's init clear. The attract demo
also has `$58` = 1, and the ending goes back through the Records menu without the title's
init, so the demo's own flag excludes it too.

Checked in Mesen (the ending forced in a Knight league race, Master class):
- **The flyover:** with each taxi, and with the sedan, it shows that car, in its colours.
- **The flag:** it's still set on the Records menu after the ending.
- **The attract demo:** run with the flag forced on, its slide-pose pieces in VRAM matched
  the demo taxi's all through, and the title cleared the flag after it.

Not checked: a real Master win (the ending was forced), and leaving the Records menu.

## The endings and the records

`tools/endings.py` (code and data at `$1F:D000`, the Master texts at `$1F:F000`).

**The Master ending's text** now reads THE RACE IS OVER... / YOU'RE A CRAZY TAXI MASTER!! /
SEE YOU ON THE NEXT FARE. / FROM AXEL (B.D. JOE, GENA, GUS; the sedan: ALL FOUR DRIVERS) /
AND THE CRAZY TAXI CREW. The text is a script (`$03:9DF1`: `F1 x y` place, `F0` space, `F2 n`
wait, `F3` clear, `F5` fade, `F4` end); there's a copy per car, and the four reads of it
(`$03:9D74`, `$9DC8`, `$9DD0`, `$9DE0`) take the copy for the car in `$0F51` (the sedan's when
its flag is set). The font has `.` `?` `'` `"` `-` and a single `!!` glyph, no comma.

**The sedan's flyover was cut short.** The flyover replays a recorded run that only works
with the first car's handling, as the attract demo does, and the sedan had its averaged
handling, so its run went off and the ending stopped after about 880 frames instead of
2230, partway through the text. In the flyover the sedan now drives with the game's own
values (`sedan_stats.py`'s test also checks the flyover flag); its whole sign-off shows.

**The Expert credits** keep the staff and end CONGRATULATIONS!! / NOW TRY 'MASTER' /
FOR YOUR CRAZY LICENSE. / SEE YOU AGAIN. (the list moved, as it's longer: the three
`LDA $02:C74F,X`). On the left, the car you drove rides along, from above (`flyover.py`'s
picture, whole, as two 16x16 sprites in its race palette; the sedan's cycles). The credits
put each letter in the next OAM entry round the buffer; they now stop at entry 125
(`$03:9C9B`), and the NMI writes the car into entries 126-127 straight to OAM, after the
game's OAM upload, with its tiles in sprite tiles 256-305 (the credits' font is 320 on).

**The records:** a record is 3 bytes, the first full (valid, practice, the car's 2 bits,
the minutes), and the sedan's car bits are Axel's. So a sedan record sets bit 7 of the
seconds byte, which is BCD (0-59) and never has it: set where a record is written
(`$02:C452`, `$C471`) and masked where the seconds are read (`$00:AB5C`, `$00:CFA0`, the
race's record times; `$02:C3B8`, the comparison that places a new time; `$03:8E9D`, the
Records screen). The save's checks are plain sums, so the bit is kept. The Records screen
queues each taxi's lives icon (`$00:CF43`, tiles 256 + 2 x car, palette 4 + car); after
Gus's, the sedan's is queued too (tiles 264-265 / 280-281), drawn in Axel's palette as a red
sedan, and the icon routine (`$03:8EF2`) uses it for a marked record.

**The sedan's paint cycle** no longer runs on the title and the Records screen (`$54` = 0).
After the Master ending the game goes to Records without the title's init, so the sedan's
flags were still set there and the cycle recoloured palette 4, Axel's icons.

Checked in Mesen:
- **The Master text**, for B.D. Joe and the sedan (the ending forced in a Knight league race):
  each line, and the sign-off with the driver's name, the sedan's in full before the fade.
- **The sedan's flyover:** 1442-3672, as long as a taxi's (1442-3679).
- **The Expert credits** (forced, with B.D. Joe and the sedan): the car on the left in
  its colours, the sedan's cycling. The credits' sprites, read back from OAM, spell the staff
  and the new closing lines, centred, and never use entries 126-127. (Forced from a race, the
  credits' font isn't loaded, so their letters show as garbage on screen; that's the same
  in the original game.)
- **A sedan record:** a race with the sedan, finished at once (lap counter set to 4 before
  the start), saved `80 80 06`, 0'00"06 marked, placed after the two equal times; Mute City
  I's records then show it as 0'00"06 with the red sedan, and Axel's with his.

Not checked: a real Master or Expert win, the race's own display of the record times, and
a sedan record of a minute or more.

## The bike taxi

A sixth car: Crazy Taxi's pedicab, a tricycle with a wooden passenger box behind, with Axel
riding it (`out/bike_taxi_views.png`; the race poses `out/bike_poses.png`). It handles with
the worst of every vehicle's values.

**Unlocking it:** win all three leagues (Knight, Queen and King), each in any class,
Beginner or harder (or unlock the sedan, which brings it too; a league's saved Master win
counts as well, for one saved before the league bits). The ending's first step
(`$03:9B9F`, which every class's league win passes before it splits on the class in `$57`; a
lost race never gets there) sets the league's bit (Knight `$08`, Queen `$10`, King `$20`, by
the league in `$90`) in the sedan's save byte (`$70:0200`, with its complement), so the
leagues can be won over separate sessions. Checked in Mesen: a forced ending in each league
sets its bit; a save with two leagues has no second page, with all three the bike.

**The league menu shows the leagues won,** each in the colour of the hardest class it was won
in: **green** Beginner, **blue** Standard, **red** Expert, **gold** Master (since 2026-12-01;
before that, gold for Master and green for the rest). A name is bright when it's the chosen
league and dim otherwise; a league not won keeps the game's own colours (`out/league_menu_colours.png`). The class comes from
the unlock bits: the sedan's for Master, Dinitial's for Expert, Bie-Bar's for Standard, the
bike's for any win. The game colours the names by their map words' high bytes (palette 2 for
the chosen league, 3 for the others) and writes only those as the cursor moves. So the car
select's setup points a won league's letters (its map words' low bytes; the menu is in the
frame's map, screen 1, rows 11, 13 and 15) at copies of the font in its class's colour. Each
row has tiles of its own, `$E0`-`$F8`: Knight's 10 letters, Queen's 7, King's 8. These tiles
are in none of the car select's maps, and they're under `$100`, since the high byte holds a
tile number's top bits. Four colours of all 11 letters wouldn't fit there. The setup uploads
each row's letters in its colour from `$23:C800`, made at build time from the game's font
(`$77A60`, 3 bits a pixel). The font's black and highlight stay the game's own colours 1 and 2,
and its two body shades go to colours 8 + 2 × class and the one after, in palettes 2 and 3.
Checked in Mesen: Knight Master, Queen Expert, King Standard; Knight Beginner, Queen Standard,
King not won; each with the cursor on every league.

**The CLASS name under the leagues is in its class's colour too,** as the colours' key:
BEGINNER green, STANDARD blue, EXPERT red, MASTER gold, dim until the cursor is on the class
row (`out/league_class_colours.png`). The game queues the class's 8 map words (ROM `$03:8A09`
+ 16 × class) for its NMI's VRAM queue (`$0420`, 8 bytes an entry; `$9F` the count) when the
class changes (`$03:89C4`, the class in `$5A`). That table's tile numbers now point at six
tiles of the class's own (`$F9`-`$FD` and `$DC`, a filler tile after the font's Z; each class
name has at most six different letters). The hook queues the class's letters in its colour
(`$23:D800`, six tiles a class) into them in the same NMI. The car select's setup puts
BEGINNER's there, the class the menu opens on, and sets the four colours on any save.
Checked in Mesen: all four classes, on a save with wins and on a blank one; the colour stays
as the menu fades into the race.

**Where it shows:** the car select has four cars a page. The first page is the game's own
four taxis; a ▼ under the list says there's more, and Down from Gus goes to the second page
(a ▲ above it leads back). There the bike is first, then Bie-Bar, then Dinitial, then the
sedan (the sedan stays the last car; a car added later goes before it), as many as are
unlocked: the unlocks are a ladder (any class, Standard, Expert, Master), each step bringing
the ones below it. The
other second-page cars show as dim icons, like the first page's: the bike's is its big icon
in its eight commonest colours, dimmed, in BG palette 0's spare entries 8-15 (tiles
`$1B0`-`$1BE`).

**The model.** Crazy Taxi has the bike's parts (the exe's record at 0xFE6FAC: wheels 17, 17,
18, 18, the frame 16, two shadows) but not where they go; they're measured from the frame
(`ct_models.BIKE`): the front wheel under the fork, the rear pair under the box, the cranks on
the chainring, turned level. Axel rides it (`ct_models.RIDER`): hips on the saddle, hands on
the grips, his legs (hips 1153, thighs 1149/1152, shins 1148/1151, shoes 1147/1150: his part
list after the chest; the taxis never needed them) reaching the pedals as the arms reach a
wheel. He sits on the centre line, so he's drawn into the bike's pictures: the hardware's
mirrored right turns don't move him, and there's no separate driver sprite.

**Graphics** (`tools/bike.py`): the sedan's pipeline as an extra car (`taxi_gfx.EXTRA_CARS`),
the palette fitted to its own pictures like the taxis' (14 colours, the rider weighted up, so
Axel keeps his green hair). Banks $20 (race tiles, views, icons, lives), $21-$22 (car-select
views), $23 (jump view, palettes, its panel, the arrow tile). The ROM is 2 MB now for them.
In a race the NMI keeps its palette in sprite palette 4 (the race starts with Axel's); on the
car select, its menu palette and orange header colours.

**The car select** (`tools/sedan.py`): the second page's cars (`$52` = 0, Axel's car, and a
flag each: the bike's `$7E:FFDF`) come from rows 4 on by table: the setup works out which
are unlocked (a set, `$7E:FFC1`: the highest step of the ladder reached, so the bike; the bike
and Bie-Bar; those and Dinitial; all four with the sedan), and the cursor's last row, each
row's car, its sprite's y and its screen come from that. The second page is one BG2 screen per
set and chosen row (ten; the list empty but for the marker, the others' dim icons and ▲, the
stats under the car's name; in bank `$2C`), swapped into the fourth row's screen by
its number; leaving it puts the game's own fourth-row screen back (a copy at `$23:B000`). The arrows
are one BG tile (`$1AF`, after the sedan's dim icon; ▲ is it flipped) in the marker's colours,
in BG1, the list's frame, which is opaque outside the list (▼ in row 25, under the bottom
row's highlighted car; ▲ in row 4). The swap
fills its vblank with the panel and its tiles, so the arrows change the next frame. The race
start's tiles, lives icon, jump view and drift tiles, and the views (the car select's spin;
its own car after the finish), read the flag as they read the sedan's.

**Its handling** (`tools/sedan_stats.py`): every value is the worst of the five vehicles' (the
sedan's average is never the worst): the least top speed, steering and turn rate (`$17`, added
to the heading each frame at `$00:95A9`); the most power lost per hit, slide and top speed
lost on low power; the slowest pit refill; the longest steering lockout (`$0D20`); the least
push given and the most taken in a bump; acceleration and the speed curve the lowest at each
step. Its panel: 2950 PS, 438 km/h, 1020 kg (the least of each: it takes the biggest push,
as the lightest car does) and the lowest acceleration curve. The handling code moved to
`$23:A000` (with three sets of values it outgrew `$13:E100`; the curve copies stay).

**The endings and records:** the Master flyover flies it from above, Axel on it (with the
game's own handling, as the sedan's), and signs off FROM AXEL ON HIS BIKE; the Expert credits
show it; a bike record has the sedan's mark (bit 7 of the seconds) with car bits 1
(`$02:C49F`), and the Records screen shows its icon (tiles 268-269 / 284-285, Axel's palette).

Checked in Mesen:
- **The car select:** the ▼ under the first page, the bike alone on the second with the ▲,
  its panel (BIKE, 2950 / 438 / 1020, the curve) and the league screen.
- **A race** with it: the bike from behind with Axel, in its colours, its lives icon.
- **The endings** (forced, Knight league): the Master flyover the full length (1492-3876),
  the bike from above, FROM AXEL ON HIS BIKE; the Expert credits with it on the left.
- **A record:** an instant finish saved `90 80 06`; Mute City I's records show it with the
  bike's icon, the sedan's with the sedan's.
- **Unchanged:** a race with Gena and with the sedan, the attract demo.

Not checked: practice mode with it, a real Master or Expert win with it, and how its handling
feels over a whole race.

## Bie-Bar

A seventh car, Bie-Bar: Axel's Cadillac painted pink, with Gena at the wheel and her hair
blonde (`out/biebar_ingame.png`). It handles like Gus's car but with the best acceleration of
the four taxis and a lower top speed.

**Unlocking it:** win all three leagues on Standard or harder (each in any of Standard,
Expert or Master; or unlock the sedan, which brings it too). The ending's first step
(`$03:9B9F`, where the bike's league bits are set) also sets the league's bit in a save byte
of its own (`$70:0202`, with its complement at `$0203`) when the class (`$57`) isn't
Beginner; a league's Master bit counts too. The league menu shows a Standard win in blue.

**Where it shows:** second on the car select's second page, after the bike and before
Dinitial and the sedan (Standard wins come with the bike's). Its panel: BIE-BAR in pink over 3800 PS,
460 km/h, 1960 kg and the best acceleration curve; its dim icon (BG tiles `$1C0`-`$1CE`) is in
its own colours in BG palette 4, which the second page doesn't otherwise show (Axel's dim
icon's): choosing a second-page row puts its menu palette there (in the colour buffer: the
NMI's panel swap already fills its vblank, and with more in it the last stat tiles were lost)
and a first-page row Axel's back (`$76180`).

**The model** (`ct_models.LOOKS`): the Cadillac's body and wheels with Gena's parts seated at
its wheel (`DRIVERS["biebar"]`: hers at the Cadillac's seat). The colours are changes to the
textures while it's drawn: every yellow pixel of the body's (127, 130, 133) turns hot pink;
every red one of Gena's head texture (270, face and hair in one) turns blonde, but for a box
round her lips. Its tail lights' marker is blue, not magenta, as the paint is pink
(`taxi_gfx.tail_mask` asks the car).

**Graphics** (`tools/biebar.py`): the taxis' pipeline as an extra car, with a driver sprite
this time (Gena, in its bank's tiles 160, 192 and 206). Banks $24 (race tiles, views, icons,
lives), $25-$26 (its views; the spin's in $3A-$3B), $27 (the rest); its drift tiles at `$13:9A00`. Its
palette: 13 colours fitted to its pictures and a fixed blonde (her hair is a few pixels, and
the fit alone lost it). Gena sits a pixel or two lower than Axel, so she has a fifth table in
the driver sprite's placements (`$13:8CB8`); the driver routine's car read (`$12:E14E`, which
`attract_demo.py` already turned into a call) now goes through `sedan.py`, which answers 4
while Bie-Bar is driving, and its AND #3 is AND #7.

**Its handling** (`tools/sedan_stats.py`): Gus's car's values (`$52` = 3 in the tables) but
for the acceleration curve, the highest of the four at each step (B.D. Joe's, the Golden
Fox's, all the way), and the top speed, 2248 (460 km/h; the table runs about 3.2 a km/h:
Axel's 457 is 2240, Gena's 462 2256). Its rows follow the bike's in the curve copies.

**The endings and records:** the Master flyover flies it from above (with the game's own
handling, as the others) and signs off FROM GENA IN THE BIE-BAR; the Expert credits show it
on the left; a Bie-Bar record has the extra cars' mark with car bits 2 (`$A0`), and the
Records screen shows its icon (tiles 270-271 / 286-287) in its own colours: the taxis'
palettes are all yellow, so it takes sprite palette 3 (free on that screen), which the icon
routine fills from its palette. (The extra cars' icons are uploaded as two strips, tiles
264-271 and 280-287, two entries of the game's 8-entry queue.)

Checked in Mesen:
- **The car select:** all three on the second page (each chosen, the others' dim icons), its
  panel (BIE-BAR, 3800 / 460 / 1960, the curve), the bike and Bie-Bar without the sedan
  (the cursor stops at Bie-Bar), R-BOW RIDER on the sedan's panel.
- **The unlock:** a forced Standard ending on Queen sets `$0202` to `02` (and the bike's bit).
- **A race:** the pink Cadillac from behind and turning, Gena blonde, its lives icon.
- **The endings** (forced): the Master flyover (the pink car from above) and FROM GENA IN THE
  BIE-BAR; the Expert credits' car; a Bie-Bar record (`A0 80 06`) on Mute City I's records
  with its pink icon.
- **Unchanged:** races with Axel, the sedan (its paint cycling) and the bike; the attract demo.

Not checked: practice mode with it, a real league win, and how its handling feels.

## Dinitial

An eighth car, Dinitial: an AE86 Trueno, white over black, from a downloaded model (the
`toyota-corolla-ae86-super-drift-3d` folder: an OBJ and its texture in a zip; the texture
carries its author's mark, RUMBLESUSHI 3D; the download came without a licence file). A drift
car: it swings wide and slides through the corners, and it's slow on the straights
(`out/dinitial_ingame.png`).

**Unlocking it:** win all three leagues on Expert or Master (or unlock the sedan). The
ending's first step also sets the league's bit in a save byte of its own (`$70:0204`, with its
complement at `$0205`) when the class is Expert or harder (`$57` = 2); a league's Master bit
counts too. The league menu shows an Expert win in red.

**Where it shows:** third on the car select's second page, before the sedan, with the bike and
Bie-Bar above it. Its panel: DINITIAL over 2800 PS, 445 km/h, 950 kg (the weight's first
digit blanked: the field has four) and Axel's acceleration curve; its dim icon (BG tiles
`$1D0`-`$1DE`) is in its own colours in BG palette 5, the next taxi's dim icon's, swapped as
Bie-Bar's is (and `$761A0` back for the first page).

**The model** (`ct_models.OBJ_CARS`, `read_obj`): read from the zip as downloaded; scaled
to about the taxis' width (0.085), turned to face +z (its nose was at -z), set on the ground,
and its normals flipped (the file's point inward: lit from inside, it rendered at half
brightness). No driver: a closed coupe, the windows tinted. Its tail lights blink as the
taxis' do: their red in the texture (a box, `lenses`) becomes a blue marker when it's loaded,
which its quantizer makes entry 7, the colour the game pulses. (The extra cars' flags and the
second page's set are at `$7E:FFC0`-`$FFC2`: they'd first gone in `$FFD8`-`$FFDA`, inside
`options.py`'s cursor table.)

**Graphics** (`tools/dinitial.py`): the pipeline as an extra car, like the bike's. Banks $28
(race tiles, views, icons, lives), $29-$2A (its views; the spin's in $3C-$3D), $2B (the rest); its drift tiles
at `$13:8E00`; its palette fitted to its pictures (14 colours). The car select's second-page
screens are in bank $2C now, and the sedan's code moved to `$2D:8000` (with four extra cars
it outgrew `$13:C200`; the title's call to it moved with it).

**Its handling** (`tools/sedan_stats.py`): Axel's car's values (his steering too) but wide
turns: the lowest turn rate of the four (B.D. Joe's, `$17` 20 slow / 10 fast against Axel's
25 / 15), with the most slide, the shortest steering lockout (`$0D20`), the least push given
and the most taken in a bump (the lightest), a top speed of 2200 (445 km/h), and Axel's
curves. (It first had the best steering and turn rate of every vehicle: it cornered tight,
the opposite of a drift.) Its rows follow Bie-Bar's in the curve copies.

**The endings and records:** the Master flyover flies it from above and signs off FROM THE
DINITIAL DRIVER; the Expert credits show it; a Dinitial record has car bits 3 (`$B0`), and
the Records screen shows its icon (tiles 266-267 / 282-283, Axel's palette).

Checked in Mesen:
- **The car select:** all four on the second page; a save with only Expert wins gives the
  bike, Bie-Bar and Dinitial; its panel (DINITIAL, 2800 / 445 / 950, the curve).
- **The unlock:** a forced Expert ending on King sets the King bit in all three bytes.
- **A race:** the AE86 from behind and turning, its lives icon.
- **The endings** (forced): the Master flyover and FROM THE DINITIAL DRIVER; the Expert
  credits' car; records of all four extra cars (`B0`, `A0`, `90`, `80`), each with its icon.
- **Unchanged:** races with the sedan (its own handling: the row table had to grow with the
  page, or its row read past it), the bike and Bie-Bar; the attract demo.

Not checked: practice mode with it, a real league win, and how its handling feels.

## The rivals sit on their shadows

F-Zero's machines hover: every car but the player's is drawn above its ground point by its
altitude (4 at rest, 5-7 bobbing while driving), scaled by distance, and its shadow is drawn
at the ground point, so the taxis floated over their shadows. `tools/grounded.py` takes the
hover (7) off the altitude where the game reads it for that lift ($03:908E), never below 0;
on the road the cars now sit on their shadows, and off a jump plate they still fly. Checked
in Mesen at the starting grid and in a race. (The game draws half the rivals' shadows on
each frame, alternately, as before.)

The player's shadow is moved up 4 pixels, so it sits under the taxi instead of mostly below
it. It isn't a sprite but window 1 (colour maths darkens the road inside it), set per line by
HDMA from a table the race start copies from $00:B1ED; the ellipse began on line 176, 8
pixels below the taxi's bottom edge, and the count of blank lines before it (43) is now 39
(`tools/grounded.py`, `out/player_shadow_up.png`).

## Files

- `tools/build.py`: builds the ROM and the patch.
- `tools/nspc_song.py`: the N-SPC encoder the songs share (bars, subroutines, sections,
  placement in sound RAM).
- `tools/aiw_song.py`: All I Want's arrangement (where the ROM's sound data is, in its
  docstring).
- `tools/ct_songs.py`: the other six songs' arrangements, where they go in sound RAM, and the
  course -> song table.
- `tools/verify_songs.py`: plays all seven songs from the built ROM's sound RAM through the
  music project's N-SPC interpreter and compares each with its arrangement, note for note
  (`--fresh` builds the blocks instead). `tools/verify_song.py` is the older All I Want-only
  check.
- `songs/CANDIDATES.md`: how the four were picked, and which course plays which song (decoded
  from the ROM's tables).
- `MIDI/`: the four songs' MIDIs (and two Guitar Pro transcriptions of Ten in 2010, unused).
- `tools/taxi_gfx.py`: the sprites of all four cars (where each piece of the Blue Falcon is, in
  its docstring), from `cadillac_turntable.png`, `impala_turntable.png`,
  `mustang_turntable.png` and `mercury_turntable.png`; `sedan_turntable.png` (the generic cars).
- `tools/taxi_name.py`: the car-select headers (the drivers' names) and the Blue Falcon's header colour.
- `tools/ct_models.py`: Crazy Taxi's four taxis as OBJ files, from the game's data.
- `tools/ctaxi_logo.py`: the C-TAXI logo's sprites, from `c-taxi.png` (shown by
  `tools/sound_viz.py`'s title-frame code).
- `tools/sound_test.py`: the sound test (a small 65816 assembler, the code at $12:8000 and its
  three hooks in the title menu).
- `tools/sound_viz.py`: its live scopes (a sound driver patch at ARAM $0770, code at $12:9000,
  an NMI hook).
- `tools/practice_music.py`: practice's song pick (code at $13:9000, two hooks in bank 0).
- `tools/sfx_volume.py`: the title's SFX VOLUME (code at $13:A000, a sound driver patch at
  ARAM $3F40 with the engines' pitch shift, three hooks in the title menu).
- `tools/options.py`: the title's OPTIONS page and its ENGINE setting (code at $13:F000, a
  hook on the menu's bound; the driver side is in `tools/sfx_volume.py`).
- `tools/bike.py`: the bike taxi's graphics (banks $20-$22) and data (bank $23), from
  `bike_turntable.png` (`python tools/ct_models.py turntable bike`); its code is in `sedan.py`.
- `tools/biebar.py`: Bie-Bar's graphics (banks $24-$26) and data (bank $27: its palettes, jump
  view, stat tiles, dim icon, the hyphen, the second page's screens), from
  `biebar_turntable.png` (`python tools/ct_models.py turntable biebar`; `ct_models.LOOKS`
  recolours the Cadillac and Gena); its code is in `sedan.py`.
- `tools/dinitial.py`: Dinitial's graphics (banks $28-$2A) and data (bank $2B; the second
  page's screens in bank $2C), from `dinitial_turntable.png` (`python tools/ct_models.py
  turntable dinitial`, from the downloaded OBJ: `ct_models.OBJ_CARS`); its code is in `sedan.py`.
- `tools/sedan.py`: the unlockable sedan (the R-Bow Rider) and the car select's second page
  (graphics in banks $1C-$1F, code at $2D:8000, hooks in the race start, the car select, the
  title, the endings and the driver sprite's car read).
- `tools/sedan_stats.py`: the sedan's averaged handling, the bike's worst and Bie-Bar's (code at $23:A000, curve copies at
  $13:E600, 14 hooks in bank $00) and its panel's numbers and curve (tiles at $1F:C000).
- `tools/grounded.py`: the rival cars on the road rather than hovering (one hook, $03:908E), and
  the player's shadow 4 pixels higher (one byte of the race's window table, $00:B1FC).
- `tools/attract_demo.py`: the attract demo's taxi (a different one each time), its tiles and
  its silence (code at $13:B000, a hook at the demo's start, $03:81D3, the NMI stub, and the
  driver's and smoke's car reads).
- `tools/flyover.py`: the Master ending's flyover, the driven car from above (code and tiles
  at $23:C000, chained into the NMI), from `overhead_views.png`.
- `tools/endings.py`: the Master text per driver, the Expert credits' lines and car, and the
  sedan's records and icon (code and data at $1F:D000, scripts at $1F:F000).
- `tools/make_ips.py`: the patch.
