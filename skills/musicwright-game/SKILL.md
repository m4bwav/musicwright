---
name: musicwright-game
description: "Use for the game side of music: seamless loops (bar-exact length, seam check), intro then loop, WAV and OGG loop points, vertical layers and stems, stingers, cue lists (from a level plan or beat chart), menu, map, combat and boss conventions, fatigue in long sessions, chiptune for a real chip (NES, C64), Unity AudioClip import, PlayScheduled, FMOD and Wwise, Steam's AI disclosure. Runs mw.py loop, seam, carry. Use on 'why does my loop click', 'make this loop seamless', 'combat music with layers', 'import music into Unity', 'played notes become a song'. A new piece of game music from a brief starts at musicwright; generating audio is musicwright-generate. Also 'refresh musicwright-game'."
---

# musicwright-game

Music that plays for hours behind a game: it must loop without a seam, leave room for sound
effects, not tire the player, and import cleanly. Script: `<this folder>/../musicwright/scripts/mw.py` (the sibling hub folder).

## Step 1: plan the set

- When the game has a level plan (a beat chart with one column per level, a `LEVEL-PLAN.md` from
  madnesswright-scenes, a design one-pager), build the cue list from it, not from genre defaults.
  Its music row gives the track per area in play order, its big and small moments set the
  intensity, a new enemy's first room gets a warning cue, a rest room gets silence or a rest cue.
  Read across the row and flag the same track in two neighbouring areas, and any area long enough
  to tire of that has one track only. Rules: adaptive.md "Cues from the level plan".
- With no plan, list the cues by game state: menu, map or deck building, combat, boss, shop or
  rest, victory, defeat, stingers. Lengths and conventions: [references/adaptive.md](references/adaptive.md).
- A turn-based or card game runs for hours: fatigue is the enemy. Prefer 2-4 min loops with A/B
  variation, several tracks per area, no hook every 20 s, a sparse 1-4 kHz range for SFX, and
  silence between fights. An action game does the reverse: a simpler track carries through a lull.
- Long-session games should rest music between songs; check with `mw.py fatigue`.
- The player performs a few notes on an instrument and they turn into a song: `mw.py carry`,
  [references/played-melody.md](references/played-melody.md).
- One main theme reused across menu, map, boss and victory (different tempo, mode, instruments)
  makes the set feel authored. Keep the motif's notes in the brief (musicwright-compose). Fragments
  as background figures and its chords with no melody tire less. A timbre that means one character
  or a success stays out of other cues.
- Build the main theme and most-heard tracks first; bosses and cutscenes last. Which technique, and
  a table of transitions between states: [references/interactive.md](references/interactive.md).
- Decide the tempo and bars per loop now. Loop length in seconds = bars x beats per bar x 60 / bpm
  (at 96 bpm in 4/4, 32 bars = 80 s).

## Step 2: generate for looping

Ask musicwright-generate for a take at the planned bpm and key, longer than the loop (loop
length + 10-20 s): a steady caption with no intro or ending words ("steady loop, no intro, no
ending", never "epic finale"), WAV or FLAC only.

## Step 3: cut the loop

`mw.py loop <take> --start <s> --bars <N> --bpm <bpm> --xfade 1.5 --out out/<name>_loop.wav [--ogg]`

- `--start` past any intro swell, on a downbeat if you can find one (look at the sheet; the
  spacing of drum stripes gives the beat).
- The tail after the loop end is crossfaded into the head, so reverb tails carry over instead
  of cutting off. The result is exactly N bars.
- An intro that plays once: add `--intro-from 0` (or the second where the intro begins). The file
  then holds the intro, the loop and its loop points, which Unity, Godot 4 and FMOD Studio read from
  a WAV. `--start` must lie at least `--xfade` into the take. `mw.py master` and `edit` keep the points.
- Read `seam`: "clean" is a ratio of 2 or less, a level jump under 3 dB and no silence at the join;
  `why` names what is wrong. "audible seam likely" means another start point, a longer crossfade, or
  another take; "check by ear" on dry drums is often only the rest before the first hit. For a level
  jump alone, `seam --bars N` says whether the bar lines inside change as much.
- The loop must also flow musically (the last bar leads back to the first chord). Only a person
  can judge that: ask them to play it three times through and listen at the seams.
- Master after looping, to the `game-music` preset, so every track sits at one level (or, to keep
  calm below combat, give them one gain with `master --shared-gain`; see musicwright-produce):
  `mw.py master out/<name>_loop.wav --preset game-music --out out/<name>_loop_master.wav`. Re-run
  `mw.py seam` on the mastered file.

Full method, intro plus loop, and layers: [references/loops.md](references/loops.md).
Chiptune that must play on a real chip (NES, Game Boy, SNES, Genesis, C64 SID, Apple II, PC speaker, AdLib OPL2, Sound Blaster, Amiga Paula): channel roles, arpeggio chords, frame tempo and tuning in [references/chiptune.md](references/chiptune.md); seeded, limit-checked jingles from procwright `sfx --chip NES --preset jingle` (or `--chip GB`, `--chip SNES`, `--chip GEN`, `--chip SID`, `--chip APPLE2`, `--chip PCSPK`, `--chip OPL2`, `--chip SB`, `--chip PAULA`).

## Step 4: into the engine

Unity: [references/unity.md](references/unity.md) (Streaming + Vorbis for music, Loop on the
AudioSource). An intro and its loop go in as one WAV with loop points; two sources and
`PlayScheduled` are for joins a script must time. Unity ignores OGG loop tags, RPG Maker reads them.
What Godot, FMOD Studio and WebAudio take: loops.md "Engines and tags". FMOD and Wwise: adaptive.md.

## Step 5: record and disclose

Each deliverable goes into `music.json` with its loop data (bars, bpm, length) and model. Steam's
Content Survey covers AI-made sound that ships with the game: put the disclosure line from
musicwright-generate's references/licences.md on the store page. Read the tags of music that other
people deliver too, before it ships (adaptive.md "Disclosure").

## Rules

- No MP3 anywhere in the loop chain: its padding adds a gap.
- No whole-mix fade or silence at a loop's edges or boundary. Composed rests mid-loop are fine.
- A loop has no standout moment unless it recurs.
- Every music file of one game at one loudness; balance against SFX in the engine mixer. Stems of
  one piece keep their relative levels: one gain for all, never a master per stem.
- Layers of one piece share length, tempo and key: render them from one take (stems) or one
  seed, never from separate unrelated renders.

## References

- [references/loops.md](references/loops.md): loop math, crossfade method, seam check, intro plus loop, loop points per engine, layers from stems.
- [references/unity.md](references/unity.md): import settings, looping, loop points, Web builds, PlayScheduled stitching, mixer snapshots.
- [references/adaptive.md](references/adaptive.md): cue list and lengths, game genres, loop types, cues from a level plan, horizontal and vertical techniques, FMOD and Wwise terms.
- [references/played-melody.md](references/played-melody.md): a played tune, its effect and the song that grows out of it: rules, files, engine timing.
- [references/interactive.md](references/interactive.md): choosing a technique, transitions, stinger kinds, layer design and fades, repetition, an implementation check.

## Maintenance

Evergreen unit: [MAINTENANCE.md](MAINTENANCE.md), [RESEARCH.md](RESEARCH.md), [CHANGELOG.md](CHANGELOG.md),
[LEARNINGS.md](LEARNINGS.md), [TESTS.md](TESTS.md), `evergreen.json`.
