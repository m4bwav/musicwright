# Played melodies that grow into a song

The player performs a short tune on an instrument, an effect goes off, and the same tune goes on as music.

```
python sfx.py melody --notes 6 --instrument ocarina --seed 7 --out songs/ --name rain_call    # sfxwright: tune, effect, rain_call.melody.json
python mw.py carry songs/rain_call.melody.json --out songs/                                   # score, enter, loop, lead-in, demo
python mw.py carry --play "A4:1 E4:1 G4:2" --tonic D4 --mode dorian --bpm 96 --out songs/     # without sfxwright: music only
```

## What makes it work

1. **The limit ends with the player.** The trigger uses five notes at most, one per button. The answer phrase is the game's, so it may use the whole scale. This contrast makes the song seem to open up.
2. **The answer leans the other way.** A tune that rises is answered by a falling phrase, and the reverse, in the rhythm the player just used.
3. **Repeat one cell.** Two times three notes is easier to remember than six.
4. **The harmony says what the tune left open.** A few notes fit several keys; the first chord decides.
5. **Two endings.** `--shape loop` ends off the first chord, so it can turn round: a place or a state. `--shape stop` ends on the major chord of home, also in a minor mode: an event that is over, such as a warp.
6. **Bring the tune back changed.** The third section plays it at half speed in the strings under itself, the fourth an octave up on bells.

Points 1 to 5 follow two published analyses of a game that did this (R-20270101-1). Point 6 uses one of their examples.

## What `carry` writes

| File | Use |
|---|---|
| `_enter.wav` | first pass, starts with the tune in full harmony |
| `_loop.wav` | every pass after it, exact in length; its start already holds the ring of its end |
| `_leadin.wav` | the home chord swelling in under the effect, gone one bar after the music enters |
| `_song.mws`, `.handoff.json` | the score to edit, and the times below |
| `_demo.wav` | tune, effect and music in one file, for a listener. Only with a `.melody.json` whose sounds are there |

`--shape stop` gives one `_song.wav` in place of enter and loop. `--seed` gives another answer and other chords, `--sections` the length, `--check` the score alone. Read `checks`: `notes_outside_mode` must be empty; `downbeats_on_chord` near 0.5 sounds suspended, near 1 settled.

## In the engine

- On the last right note, at time T: start the effect and the lead-in at T, `enter` at T + `music_at_s`, `loop` at T + `music_at_s` + `loop_s`. Schedule all of them at once on the audio clock (Unity: `PlayScheduled`, [unity.md](unity.md)). Never start music from a frame update.
- The player's own tempo does not matter: the effect starts when they finish and carries the clock from there.
- Leave the effect playing when the music enters. It rings on for `bleed_s`; cutting it there is the mistake that makes the two sound pasted together.
- Fade the area music out over the last notes, or duck it as soon as the instrument comes out.
- Tunes that hold one another go off early. sfxwright's `melody --check` lists them.
- Use the same piece later as background music, without the effect, where the tune belongs.

The render is a sketch for General MIDI sounds. For a performed version, cover the enter pass with `mw.py gen --task cover`; a cover can drift from the tempo, so check its length before you schedule it. Nobody has judged a `carry` piece by ear yet.
