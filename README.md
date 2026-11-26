# F-Zero C-Taxi

A quick hack of F-Zero (SNES, US): the Blue Falcon is a taxi (`taxianimation.gif`), and every
course plays one of Crazy Taxi's songs instead of its own theme, as F-Zero's own sound driver
plays them, on F-Zero's own instruments. Each league's five races play the five songs once
each: **All I Want** on its Mute City, then **Them and Us**, **Ten in 2010**, **Way Down the
Line** and **Inner Logic**. The title screen plays **Change the World**.

- Play: open `out/F-Zero C-Taxi.sfc` in Mesen (or any SNES emulator).
- Share: `out/F-Zero C-Taxi.ips` patches an untouched `F-ZERO (U) [!]` ROM (512 KB, no header,
  MD5 `6f334790120e1fe1a972ff184d2cfc50`) into the same file.
- Rebuild: `python tools/build.py` (needs `mido`, `numpy`, `pillow`; reads the ROM from the
  zip here, All I Want's MIDI from `C:/Projects/music/aiw/Alliwant.mid` and the other four
  from `MIDI/`).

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

The text in the race HUD's font (the track's number and name, SFX VOLUME, ENGINE) and the
sliders now use sprite palettes 6 and 7 (7 when chosen), which nothing on the title uses once
the menu is up: the menu's greens with a black shadow. In the menu's own palette that
font's shadow colour is white, which gave the letters a white border.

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
background on and off: `out/sound_test_bg.png`). The title's own theme (Change the World,
which plays from power-on) shows on them too once X has turned the background off or brought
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
| 04 | 4 | CHANGE THE WORLD | the title screen (it replaces the title theme) |
| 05 | 5 | RECORDS | the records screen's music |
| 06 | 7 | SONG 7 | started from race code ($00:B58D); not identified |
| 07 | 8 | ALL I WANT | Mute City I, II, III |
| 08 | 9 | THEM AND US | Big Blue, Red Canyon I, II |
| 09 | 12 | TEN IN 2010 | Sand Ocean, Port Town I, II |
| 10 | 13 | WAY DOWN THE LINE | Death Wind I, II, White Land I |
| 11 | 16 | INNER LOGIC | Silence, Fire Field, White Land II |

Songs 8-17 are the course songs: the game uploads the number to sound RAM ($07FE) and plays
"song 6", and the sound test does the same, through the game's own upload code. Song 6 is that
slot itself, and 10, 11, 14, 15 and 17 are left out: no course plays them now, and their
song-table entries point at the new songs. Details in `tools/sound_test.py`. Checked in
Mesen: every track reaches the driver as its song, left wraps from 01 to 11, idling on the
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

The options page's rows: SOUND TEST 104, the track's name 122, SFX VOLUME 144, ENGINE 166.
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
six, starting from the course's own. Its name shows under the course's, in the screen's
blue, and it plays there as a preview (the screen was silent). The pick stays while the
course changes and for the next practice races. The title screen clears it, so Grand Prix
always plays the courses' own songs. `tools/practice_music.py` (code at $13:9000, names at
$13:9400) has the details:
- **Screen:** a hook in COURSE SELECT's frame ($00:8B1D) reads left and right, draws the name
  in OAM entries 65-92, and starts the preview as the sound test does.
- **Race:** a hook where a race picks its song ($00:F7E1, the course table $03:9E68) returns
  the pick's upload stream instead of the course's.
- **Change the World in races:** it plays as song 15, which no course uses
  (`ct_songs.ALIASES`), because the driver handles sound effects differently while song 4
  plays.
- **State:** kept at $7E:FFF0-$7E:FFF3. A first try at $7E:1F8C sat in the stack's reach and
  got overwritten.

Checked in Mesen:
- Mute City I's preview starts on its own song (All I Want).
- Five presses of right step through to Change the World (driver song 15), and left steps back.
- The pick stays on the next course, and the race plays it.
- After the title, a Grand Prix race on Mute City I plays All I Want.

Not checked: coming back to COURSE SELECT after a finished practice race (the preview should
restart then).

## The music

Every course plays one of Crazy Taxi's songs (the original game's licensed songs), arranged
from fan MIDIs for the five voices a course song gets (the engine and sound effects keep
5-7). Each league's five races play the five songs once each:

| League | All I Want | Them and Us | Ten in 2010 | Way Down the Line | Inner Logic |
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
| Inner Logic (Bad Religion) | 16 | Fred the Necromancer's, VGMusic (`MIDI/`) | bars 3-120, 3:10 | 149 |
| Change the World (The Offspring), the title screen | 4 | Denis Zalevsky's (`MIDI/`) | bars 2-186, 4:37 | 151, 166 from bar 34, 149 from 117, 166 from 150 |

Every song plays whole (Way Down the Line without its slow intro, Ten in 2010 without its two
silent bars, Inner Logic without the guitar's two-bar intro before the band comes in) and loops
back to its start. Which course plays which song is the game's own table at ROM $03:9E68, one
byte per course (how a league and course become its index is in `songs/CANDIDATES.md`).
`tools/ct_songs.py` rewrites it. The game's own course themes are gone, to make room.

Change the World replaces the title theme as song 4, so the title screen (and every other
place the game starts song 4) plays it with no code change. Its data starts at the old theme's
address ($3CC0, which the song table already points at) and spills into the shared pool; about
1.3 KB of sound RAM is still free. It stays song 4 on purpose: the driver handles sound effects
differently while songs 0, 4 or 5 play (the menus' songs, $1613). Its drums differ from the other
songs'. The intro's tom groove (bars 2-32 and 118-148) is written from the record (the user's
copy of Crazy Taxi's main-menu music), not the MIDI: kick on the beats, toms stepping down on
the off-beats (high-mid-floor, then mid-floor; `groove` in its entry), its toms pitched like
the record's (about 178, 122 and 104 Hz; see the drums row below). The higher toms win over a kick on the
same beat. The drum voice is left out of the echo (`echo_voices`): in the drums-only intro its
80 ms repeat doubled every hit. It is also the first song after power-on, when the 10 KB
echo buffer at $D000 still holds whatever sound RAM powered up with. The old title theme
turned echo on at volume 0, which cleared that out silently; with the course songs' echo
volume ($28) it came out as a loud pop on the first beat (checked in a Mesen power-on
recording). So the song starts with echo volume 0 and turns it up one beat in (`quiet_echo`). The title waits about 20 s
before its attract demo, and the song opens with eight bars of drums alone (about 12 s), so
the title mostly plays that intro; the whole song is on the sound test. Song 7 (unidentified,
1,086 bytes at $1FFA) is untouched.

The voices, the same in all six songs:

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

**No wind on Death Wind.** The sound driver plays Death Wind's wind on voices 3 and 4 whenever
song 17 plays (code at $0A40: `cmp $04,#$11`); the original Death Wind music used only voices
0-2. So Way Down the Line is song 13 rather than 17, and no course plays song 17: Death Wind
has no wind any more. Pointing the Death Wind courses back at song 17 would bring the wind
back, and the wind would take the vocal and drums.

Not by ear yet: the mix (`MIX` in `tools/aiw_song.py`, shared by all six songs, set from the
samples' levels), the vocals' octave, Inner Logic's guitar parts.

Checked:
- `tools/verify_songs.py` plays all six songs from the built ROM's sound RAM through the
  music project's N-SPC interpreter. Each matches its arrangement note for note (time, note,
  instrument), over the first pass and once more round the loop. It also checks that every
  song number 8-17 points at one of the five songs, and that the course table gives each
  league each song once.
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

The five songs take 13,865 of those 18,223 bytes, and 4,358 are left. Repeated bars and phrases
are subroutines. The new songs' playlists sit where songs 9, 12, 13 and 16 already pointed,
and the song table's entries for 10, 11, 14, 15 and 17, which no course plays now, point at
12, 16, 13, 16 and 13. So no entry points at overwritten data.

$F800-$FFBF, above the echo buffer, looks free but isn't: the driver writes the engine's sound
there all the time.

The stream couldn't grow in place, so the ROM is expanded to 1 MB and the stream copied to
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
24 lines between the logo and GRAND PRIX: 111 x 24 pixels, drawn 1.3x wider than the PNG
(squeezed to that height at its own proportions, the T, A, X and I run together). It's 14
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

## The unlockable sedan

A fifth car: Crazy Taxi's traffic sedan, its paint going through every hue (48 steps, about
2.4 s a round). It drives with the average of the four taxis' handling (see "The sedan's
stats" below).

**Unlocking it:**
- **Win the Master class in all three leagues.** Each league's Master ending is now recorded
  in the save (a byte the game never used, with its complement to tell it from a new save's
  garbage), so this lasts.
- **Or, on the title menu, press L R L R L R.** The menu's confirm sound answers. This lasts
  until power-off and doesn't touch the save.

**Where it shows:** once unlocked, the car select has five rows (the list closes up to a
32-pixel pitch) with the sedan under Gus; its panel reads SEDAN, with the averaged stats and
acceleration curve (Axel's engine unit line), and its header box and the dim icon cycle colours too. In the race it's the sedan from every angle,
including the jump view, the drift, the lives icon and the car-select spin.

**How:** `tools/sedan.py`. In short, the game's car index stays Axel's and a flag says it's
the sedan; the race start's tile, lives icon, jump view and drift uploads read the flag; the
car select's four ready-made panels are rebuilt from the game's own maps with five rows, and
the sedan's panel swaps into the fourth row's screen when its row is chosen; the hue is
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
- **The cheat, and the saved flag:** each gives the five rows, the sedan's row and spin,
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
car's three tiles (96 bytes, at `$13:D000` after the code) to where the game looks, every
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
- `tools/nspc_song.py`: the N-SPC encoder the five songs share (bars, subroutines, sections,
  placement in sound RAM).
- `tools/aiw_song.py`: All I Want's arrangement (where the ROM's sound data is, in its
  docstring).
- `tools/ct_songs.py`: the other four songs' arrangements, where they go in sound RAM, and the
  course -> song table.
- `tools/verify_songs.py`: plays all five songs from the built ROM's sound RAM through the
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
- `tools/sedan.py`: the unlockable sedan (graphics in banks $1C-$1F, code at $13:C200, hooks
  in the race start, the car select, the title and the Master ending).
- `tools/sedan_stats.py`: the sedan's averaged handling (code at $13:E100, curve copies at
  $13:E600, 14 hooks in bank $00) and its panel's numbers and curve (tiles at $1F:C000).
- `tools/grounded.py`: the rival cars on the road rather than hovering (one hook, $03:908E), and
  the player's shadow 4 pixels higher (one byte of the race's window table, $00:B1FC).
- `tools/attract_demo.py`: the attract demo's taxi (a different one each time), its tiles and
  its silence (code at $13:B000, a hook at the demo's start, $03:81D3, the NMI stub, and the
  driver's and smoke's car reads).
- `tools/flyover.py`: the Master ending's flyover, the driven car from above (code and tiles
  at $13:D000, chained into the NMI), from `overhead_views.png`.
- `tools/endings.py`: the Master text per driver, the Expert credits' lines and car, and the
  sedan's records and icon (code and data at $1F:D000, scripts at $1F:F000).
- `tools/make_ips.py`: the patch.
