# Notation to audio and back (checked 2026-10-18)

`mw.py render`, `notate` and `transcribe` turn written music into sound and recordings into
written music. The readers and writers are standard-library Python (`scripts/notation.py` beside
mw.py). The sound and the pitch tracking come from optional tools the user installs. Research:
R-20261018-1 in [../RESEARCH.md](../RESEARCH.md).

## Play notation or tabs

```bash
mw.py render tune.abc --check                       # read it, list bars that do not add up
mw.py render tune.abc --out out/tune.wav            # + out/tune.mid
mw.py render riff.txt --bpm 112 --out out/riff.wav  # ASCII guitar or bass tab
mw.py render song.musicxml --program flute --transpose -2 --out out/song.flac
mw.py render pcg_song.json --synth builtin --twice --out out/song.wav --mp4 out/song.mp4  # procwright JSON
mw.py spread seed1.json seed2.json seed3.json       # expressive range over seeds; samey flag
```

| Input | Read | Not read (reported, never guessed) |
|---|---|---|
| ABC (`.abc`, or text with X: and K:) | ABC 2.1 notes, accidentals and key signatures with modes, lengths, rests, ties, chords `[CEG]`, broken rhythm `>` `<`, tuplets `(3`, repeats `|: :|` with endings `[1 [2`, voices `V:`, `%%MIDI program`, inline fields, chord symbols (`--chords` plays them, each chord after the first in the inversion nearest the last; `--root-chords` for root position) | grace notes, lyrics, decorations as sound, `%%` directives other than MIDI program |
| Score text (`.mws`, or text with `melody:`, `chords:` or `part` lines) | see Score text below | key signatures (write sharps and flats on each pitch), ties, dynamics |
| ASCII tab (`.txt`) | 4 to 8 string lines (`e|--0--3--|`), multi-digit frets, labelled tunings, bar lines, slides `5/7` `7\5` `5s7` `/7` and vibrato `7~` (see Slides below); `--tuning` for others (dropd, dadgad, openg, bass, bass5, guitar7, ukulele, or `E2,A2,D3,G3,B3,E4`) | rhythm (tabs carry none: the usual gap between notes counts as an eighth note unless `--tab-step` says), bends (`b`), hammer-ons and pull-offs as legato |
| procwright JSON (`.json`) | `pcg.py chords` (SATB pad + bass, 2 beats a chord, last held twice, 80 BPM), `melody` (16 steps a bar, roman numerals as chord labels, 100 BPM), `rhythm` (kick/snare/hat patterns + melody, 110 BPM), or `{"chords": .., "melody": .., "rhythm": ..}` (one bar a chord) | procwright's own synth timbres (the render uses mw.py's synths) |
| MusicXML (`.musicxml`, `.xml`, `.mxl`) | partwise scores: parts with their MIDI programs, chords, backup and forward (several voices), ties, repeats and endings, tempo marks | timewise scores, grace and cue notes |
| MIDI (`.mid`) | format 0 and 1, tempo map, time and key signature, programs, the drum channel | SMPTE timing, pan and other controllers (the render is mono; for stereo, run the .mid through FluidSynth directly) |
| Guitar Pro | not read: open it in MuseScore (free) or TuxGuitar and export MusicXML | |

Sound:

- **FluidSynth + a SoundFont** (General MIDI instruments): used when both are found. FluidSynth
  is LGPL-2.1: a small zip on Windows (Scoop `extras/fluidsynth`; Chocolatey lags behind),
  `brew install fluid-synth`, or the Linux package. Use 2.6.4 or later for MIDI files and
  SoundFonts from other people: 2.6.3 and 2.6.4 fix memory bugs that crafted files trigger.
  GeneralUser GS (32 MB) allows use in your own music, private or commercial; MuseScore_General is MIT. Point mw.py at them with
  `MUSICWRIGHT_FLUIDSYNTH` or `"fluidsynth"`, and `--sf2`, `MUSICWRIGHT_SOUNDFONT` or `"soundfont"`, in the studio
  `config.json`. Renders come out quiet (about -20 to -26 LUFS); master them afterwards.
- **Built-in synth** otherwise: plucked strings for guitars, basses and harps, a soft wind
  tone, bells and an organ. It is a sketch, good enough to check notes and to use as a source.
- **Make it sound performed**: use the render as the source of an ACE-Step cover,
  `mw.py gen --recipe acestep-rest --task cover --src out/tune.wav --strength 0.6 --caption "..."`.
  ACE-Step has no MIDI input; its docs give strength 1.0 strong, 0.5 balanced, 0.1 loose, with
  examples at 0.7-0.8. Nobody has published results for synth renders as cover sources (an
  upstream attempt was reverted the day it merged), so sweep 0.5-0.9 and let the listener pick.

Models writing ABC: benchmarks find good syntax but weak structure, so always run
`mw.py render --check` on ABC an agent wrote. A bar that is too long or too short almost always
means a wrong note length. Fix it before rendering.

`--mp4 out.mp4` (any input) muxes the render with a 640x360 piano-roll video from the vendored `avclip.py` (procwright's): pitched rows high to low, drums below, chord labels on a strip; each part lights while it sounds and a playhead runs at t/duration. Use it for wiki and README examples, where an uploaded H.264+AAC MP4 plays inline and an audio file does not. `--twice` renders the built-in synth twice and reports `determinism.same_bytes`; FluidSynth output is not promised identical.

## Score text an agent can write

A `.mws` file is the shortest way to write a sketch: one line per job, no bar lines to count.

```text
title: Night road
bpm: 96
meter: 4/4
program: piano                 # default General MIDI program for the parts
chords: Am7/G:4 F:2 G          # symbol:beats, slash bass, bare symbol = one bar
melody: C4+E4:2 >G4:1 -:1      # pitch:beats; + stacks a chord, > slides in from the last note, - rests
melody: A4:1/2 B4              # more of the same part; no :beats keeps the last length
part bass 33: A2:4 F2:2 G2:2   # a named part with its program
```

A part named after a preset needs no program: drums `kick snare brush rim clap hat openhat shaker ride tom` take steps (`x` hit, `X` accent, `.` rest, half a beat each unless `:1/4`, `*4` repeats: `part kick: x...x...*4`); pitched `pad lead bass keys piano strings harp bells flute pluck organ` take notes. `mw.py arrange --parts kick,shaker,pad,bass,lead --chords "Am F C G" --bars 8 --out s.mws` writes a stock first draft from such a list (one chord a bar, cycled) to edit by hand.

Chord lines always play (no `--chords` needed). A `>` slide uses the string model, like tab slides. Errors name the line. Idea from vitaminclaude/voidstruck (PolyForm Strict: our own words, no code).

## Slides

Tab slides play as one pluck that glides, not a re-pluck: the slide notes get their own track and MIDI channel, RPN 0 sets the bend range to +-12 (the General MIDI default of +-2 is why most MIDI slides fail), and a pitch-bend curve does the glide (90-320 ms, longer for wider moves), a 0.08 semitone overshoot that settles in 200 ms, and late vibrato (5 Hz, +-0.3 semitones, after 0.3 s on notes held over 0.6 s; `~` asks for it sooner). FluidSynth and sfizz honour RPN 0. A glide past 12 semitones re-plucks with a warning. Keep a slide line monophonic.

- `--slide-engine midi` (default): the SoundFont plays the glide. Pick a steel or lap steel patch.
- `--slide-engine string`: a plucked-string model plays the slide track (one pluck, glide, bar scrape), mixed under the FluidSynth render at -6 dB. The built-in synth always uses it. In one blind A/B a listener preferred this kind of model to sampled slides, while recorded samples won for plain plucks: keep samples for picking and the model for the slide line.
- Writing slides in MIDI by hand: set RPN 0 first, one note-on per slide, approach a target from 1/8 to 1/2 semitone below over 30-80 ms, overshoot slightly and settle, vibrato late and wide (4-6 Hz, +-20 to 40 cents).

Study and sources: the repository's ai-docs/research/2026-11-13-slide-guitar-study.md.

## Write notation from MIDI, ABC, MusicXML or tab

```bash
mw.py notate take.mid --bpm 66 --out score.musicxml   # open in MuseScore to read, fix, print
mw.py notate tune.abc --out tune.txt --tuning guitar  # tab (frets up to --max-fret 15)
mw.py notate riff.txt --out riff.abc
```

Notes snap to a sixteenth grid (`--grid 2` for eighths), so triplets and free rhythm come out
approximate. On a MIDI file `--bpm` keeps every note where it sounds and counts it in that tempo,
which is what a performance needs; on ABC, MusicXML and tab it sets the playing speed.

## Transcribe a recording

```bash
mw.py transcribe flute.flac --out notes/flute.mid --to abc,musicxml --lowest C4 --highest A5 --bpm 66
mw.py transcribe band.wav --engine basic-pitch --out notes/band.mid --to musicxml
```

- **pyin** (default) follows one line: one instrument, one note at a time. It uses librosa;
  without it mw.py prints the `uv run` line that brings it in for one run.
- **basic-pitch** (Apache-2.0) handles several notes at once, but works best on one instrument
  at a time. It does not install on Python 3.12 or newer. On Windows with Python 3.11 it also
  needs NumPy below 2 and setuptools below 81 (tested 2026-10-18):
  `uv tool install --python 3.11 basic-pitch --with "numpy<2" --with "setuptools<81"`. It is a few
  hundred MB with TensorFlow. `MUSICWRIGHT_BASIC_PITCH` can name a wrapper.
- For a full mix, split stems first (Demucs 4.1.0 from adefossez/demucs, MIT code but no clear licence on the weights; the original
  facebookresearch repository is archived), or ACE-Step `extract` on a base checkpoint, then
  transcribe each stem.
- Both engines read hiss and hum in the rests as notes, and pyin jumps octaves on breathy
  tones. So mw.py drops notes more than `--gate` dB (default 35) under the loud passages and
  outside `--lowest`/`--highest`. Set the range to the instrument's real range.
- On a free-time take the rhythm is a guess against `--bpm`. Check `mw.py pulse` first.
- A tempo reading at half or double the felt tempo is ambiguity, not an error: the same tune
  fits 2/4 or 4/4 at another tempo. Snapping to a fine grid can garble triplets and expressive
  timing (even swap which note is longer), so expect to fix rhythms by hand (Roads, The Computer
  Music Tutorial 2e, ch. 35).
- Measured on a 41 s breathy solo flute: where both engines heard a note, they agreed on the
  pitch 72% of the time and on the pitch class 81%. Treat a transcription as a draft to read and
  fix in MuseScore, then render it back and compare by ear. Polyphonic results are weaker: one evaluation scored 0.2-0.7 by dataset (Lerch 7.3.5.3), so several notes at once give a sketch to correct, not a score.
- **MuScriptor** (2026-07, not tried here) reads a full mix into multi-instrument MIDI:
  `uvx muscriptor transcribe band.wav`. Its code is MIT but its weights are CC BY-NC 4.0 behind a
  Hugging Face licence click, so keep it away from anything that may be sold.
- Not covered: drum transcription (the usual model, ADTOF, is non-commercial), guitar audio
  straight to tab (models exist in papers; no maintained code found), piano-specific models.

## Bridges and other tools

MuseScore Studio 4.7 (free) opens MusicXML and MIDI and exports PDF, PNG and audio:
`MuseScore4 -o out.pdf in.musicxml` (unverified here). music21 (BSD-3, Python 3.11+), abcMIDI
(GPL-2.0) and alphaTab (Guitar Pro in JavaScript) are alternatives when the stdlib readers fall
short. Notation MCP servers (mcp-musescore, music21-mcp-server, midi-mcp-server) are in
[symbolic.md](symbolic.md).
