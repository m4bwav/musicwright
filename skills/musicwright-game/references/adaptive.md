# Game music sets and adaptive music

## Cues and lengths (practice)

| Cue | Length | Notes |
|---|---|---|
| Title / main menu | 1-3 min loop | main theme; may have a one-shot intro |
| Map / deck building | 2-4 min loop, 2-3 variants | mid tempo, low fatigue, no hook every 20 s |
| Combat / encounter | 1.5-3 min loop plus intensity layers | boss gets its own |
| Chase | loop, like combat | driving; ends on a stinger when the chase is won or lost |
| Ambient / exploration | 3-6 min or generative | sparse, slow harmonic rhythm |
| Mystery | loop or one-shot | the first time the player enters a new place; unresolved, sparse |
| Shop / rest | 1-2 min | warm, light |
| Stinger | 1-8 s | neutral (pentatonic or unpitched) and played at once by default; in the bed's key and quantised by choice. Kinds: interactive.md |
| Warning | a stinger or a layer | a hazard ahead or enemies about to arrive; marks a new enemy's first appearance |
| Victory / defeat | 5-20 s | victory resolves (often bVI-bVII-I); defeat falls |
| Villain motif | a phrase, not a track | the antagonist's own few notes, woven into any cue where they appear |
| In-game one-shot | a phrase | ends at an unpredictable moment, so its end thins out into the atmosphere |
| Tutorial / puzzle | loop | tutorial may be interrupted repeatedly and adds no stress; puzzle sets a mood for thinking, rarely action music |
| Pause menu | loop | subdued, sits over a pause; not the title track |
| Minigame / diegetic | any | breaks style on purpose; a radio or jukebox can play anything |
| Scripted event / cutscene | fitted | builds and stops allowed in scripted events, whose timing is not fixed; cutscenes score like film and develop themes |
| Attract mode | short | a fast medley of themes |

Build order: global tracks and the main theme first, since they define the style and get tested for fatigue longest; boss tracks and cutscenes last, so they can reuse the themes.

Ask of each cue what its job is: state of mind, world builder, pace setter, audience, branding or demarcation.

## By game genre

Conventions as of 2014 (Phillips ch. 5), a starting point. Check a current game in the genre before writing a brief.

| Genre | Usual music |
|---|---|
| Shooter | rock drive plus orchestra, sometimes choir |
| Platformer, puzzle | anything goes |
| Action-adventure, Western RPG | orchestra, some rock |
| Northeast Asian RPG | orchestra and rock mixed with techno, retro-pop, ballads |
| Survival horror | atmospheric orchestra, some metal |
| Racing | hard electronica, a strong tradition to keep; players expect full song-form tracks |
| Simulation, strategy | rock, orchestra or both |
| Life sim | friendly: light orchestra, pop, almost no rock |
| Fighting | all kinds of rock, occasional orchestra |
| Stealth | dark suspense: orchestra with synth or rock beats |

Brief notes:

- Sim, strategy and puzzle: overlapping ostinati with slow change. A melodic cinematic score can sit on top of the game.
- Horror: edgy rather than constantly frightening, or the real scares lose force.
- Racing and fast action: speed comes from contrast. Fast rhythm over slow harmony reads faster than a fast tempo alone.
- Competitive shooter: music on events only, since players hunt by sound; avoid snares that read as gunfire.

## Building a loop

A landmark tells the player they are walking in circles: a returning chorus, a surprise, a sudden burst. Song form is the worst case. The opposite failure is blandness, so do not strip all melody to be safe. Caption words are untested.

| Length | Type | Caption words |
|---|---|---|
| under 60 s | repeating figure | single ostinato over a pedal, static harmony, no melody |
| any | slow texture (suits dark moods, blends with effects) | slow swelling chords, no pulse, melody fragments only |
| 1.5-4 min | small equal events, no peak | constant small flourishes, no climax, even energy |
| 1.5-4 min | perpetual development | melody evolving continuously, no repeated chorus |
| 5 min and up | succession of variations | linked movements in `mw.py join`, each in a related key |

## Cues from the level plan

After Rogers, *Level Up!* (Levels 4, 10, 13 and 17).

- **Take the cues from the plan.** A beat chart has one column per level and a music row; a
  room table has big and small moments. Map each area to its track and each big moment to an
  intensity step or a boss cue. A new enemy's first appearance gets a warning; a rest room gets
  silence or a rest cue.
- **Rotate.** Give an area or world at least two tracks and alternate them, so one never plays
  twice running, and do not put the same track in two neighbouring columns of the plan. Classic
  games do reuse one level theme on purpose; when a repeat is meant, the plan says so.
- **Energy a notch above the screen** for action and traversal cues: slow music makes players
  move slowly. Not for long map, deck-building or ambient beds, where the low-fatigue rules in
  the skill's Step 1 win.
- **The title screen gets the most distinctive piece.** It tells the player what kind of game this is. Distinctive need not mean loud: it sits under menus, is heard at every launch, and an anthem over first options and tutorials can add to a new player's anxiety.
- **Silence and ducking are events.** Drop the music for a big reveal, a power-up or a
  slow-motion moment; muffle or slow it during bullet time. Silence used everywhere stops
  meaning anything. Withdrawing music also says nothing more is here, so check a rest room's
  silence is not misread that way. In action games a simpler version of the track (drop the top
  stems) carries a lull between waves better than silence: it is not over yet.
- **Stingers point the right way.** Success rises in pitch, failure falls, and every fight ends
  on a victory stinger.
- **A visual twin for every cue that carries information.** A warning, a timer or an enemy
  about to arrive must also show on screen, for players who cannot hear it.

## Techniques

Which to use, transitions, stinger kinds, layer fades and a flip-flop guard: [interactive.md](interactive.md).

- **Horizontal re-sequencing**: switch segments (explore → combat → victory) at musical
  boundaries (next bar, next beat, a cue point), with transition segments or stingers.
- **Vertical layering**: stems of one piece in sync; game state fades layers (drums when enemies
  appear, brass when health is low). Same length, tempo and key for every stem.
  Every playing stem costs mixer DSP even at zero volume (a profiling pass found four stems taking over half
  the audio DSP; Lanham ch. 5, 11): keep to about four stems on mobile or web, and stop an idle stem only
  if it can rejoin in sync (`PlayScheduled` at its offset).
- **Stingers**: short phrases over or between music on events. Play at once when the event must be felt
  now, which is the usual case, with neutral content because the chord underneath is unknown. Quantise
  in music-driven games, or when the engine knows the beat and a short delay is acceptable.
- **One parameter**: a 0-1 intensity or threat value drives layers and switches.
- **Layers by subtraction**: render or write the fullest version first and take the quieter
  intensity layers from it (stems of that one take), so every layer shares key, tempo and length
  (after DeSantis, *Making Music* ch. 63, 72). Layers rendered separately rarely agree.
- **Beds that never repeat**: two or three ambient layers whose lengths share no factor, for
  example 23, 37 and 41 s. Make each a seamless loop (`mw.py loop`, then `mw.py seam`); together
  they line up again only after hours (23 x 37 x 41 s is almost 10 h). Keep them in one key and without a
  beat, since a pulse would drift between layers (DeSantis ch. 37). One exception: a rhythm-only
  layer with no pitch may drift on purpose over a loosely timed ambient layer (Sweet ch. 9, the Halo scores).

- Wait 1-3 s in a new game state before switching music, so brief changes do not flip it (one author's advice, untested). Also hold after a change: interactive.md "Implementation check".

## Live code sequencer (WebAudio)

When the music is played by code (WebAudio oscillators or samples scheduled at runtime) rather than from rendered files, tempo, mode and density become live game parameters (R-20261118-1).

- **Pick it** for small web or jam games with no audio files, or when game state should drive tempo or key, not only layers.
- **Write notes as scale degrees**, not pitches: one function maps degree to frequency through the current scale, so a mode change re-tunes the whole song. In minor, raise the 7th over the V chord.
- **Schedule ahead**: a timer fills the next 100-200 ms of notes on the audio clock; never time notes with the frame loop; a longer window (one shipped web action RPG uses 0.5 s) survives a stalled tab better at the cost of slower reaction, so keep state changes on gains, not on already-queued notes.
- **Tempo from state**: base bpm + k x progress, capped; fixed tempos for title and finale.
- **Layers by threshold**: pad, arpeggio and extra voices enter as progress passes set values.
- **Drop a layer by its notes, not its gain**: stop scheduling the layer's new notes and keep its step counter running while it is silent, so the notes already sounding ring out and the layer returns in phase. Ramp its gain only when it must be silent inside the schedule window. In a toy sequencer the gate kept all of the ringing from before the drop and a hard gain cut kept none; a counter paused during the silence came back out of step with the pattern (after Huguenard, "Making a Music System", Designing Sound, 2016).
<!-- harvestwright: designingsound-procedural-2 https://designingsound.org/2016/09/28/making-a-music-system-wrap-up/ tier - 2026-12-21 -->
- **Smooth the intensity value, rise fast and fall slow**: follow combat "heat" with about 1 s up and 2.5 s down, so one stray hit does not start the fight music and a lull does not drop it.
- **Switch with two thresholds**: enter the fight stance at heat 0.5 and leave at 0.25; one threshold flickers. Ramp the fight layer's gain across heat 0.15 to 0.75 so it is heard before the switch, and ignore gain changes under 0.02.
- **New gain buses per piece**: a new piece (biome, boss) gets fresh buses and the old ones fade and are retired over about 0.12 s, so no voice from the last piece hangs on. Start values read from the same game's code (harvest kevintngo-audio, 2026-11-28), not measured by ear.
- **Change mode on a bar line only** (for example minor to its parallel major at half progress), with a short run or glissando to carry it.
- **Stingers and pitched SFX read the live scale**: take notes from a pentatonic of the current mode so they always fit.

## Middleware terms

- **Wwise**: Music Switch Container (chooses by State or Switch), Music Playlist Container,
  Music Segment with Entry and Exit Cues, Stingers, transition rules synced to Immediate, Entry
  Cue, Next Bar, Next Beat or a custom cue. Free indie tier (check current terms).
- **FMOD Studio** (2.04 manual, read 2026-12-23): timeline with loop regions, destination markers,
  transition markers, transition regions and magnet regions, each with parameter conditions;
  transition timelines hold a crossfade or a bridge. Only the transition and magnet *regions* can be
  quantised to bars and beats, and without a tempo marker they count 120 bpm in 4/4, so set one per
  cue. Offset "Relative" lands at the same place in the bar when jumping between parallel sections,
  even at another bpm. A single instrument set to loop uses the loop points inside its audio file.
  Its Indie licence is free under USD 200,000 revenue a year and a USD 600,000 development budget
  (fmod.com, 2026-12-23); larger ones pay per game.
- **Unity alone**: AudioMixer snapshots for layer volumes, `PlayScheduled` for bar-quantised
  switches, two sources per layer for crossfades (unity.md).

## Disclosure

Steam's Content Survey asks about AI content that ships with the game, sound included:
pre-generated music is described like any content. Keep the model and licence per file in
`music.json` so the answer is a copy-paste.

Ask the same of music that someone else delivers, and look yourself: `ffprobe -v error -show_format
-show_streams <file>` prints the tags a generator leaves behind. In November 2026 an update of *The
Binding of Isaac: Repentance+* shipped 14 music files, some with a music generator's metadata still in
them and none disclosed. Its creator said they had not known; after negative reviews the publisher
removed the files (80.lv, 2026-11-23, R-20261223-4). Clean tags prove nothing: an export drops them.
