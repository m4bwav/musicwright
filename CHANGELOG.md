# Changelog

Plugin versions. Reasoned changes per skill are in each `skills/<name>/CHANGELOG.md`.

## 0.7.1 (2027-01-02)

- musicwright-produce: the hiss recipe works on loud hiss too. The old one (`nf=-50:tn=1`) took 0 to 3 dB off hiss over -45 dB; with the floor read from the track it is 7 dB every time.

## 0.7.0 (2027-01-02)

- `mw.py duck --carve DB` dips the music around 1.7 kHz while somebody speaks and lets it back in the pauses, on top of the duck. On loud music a speech recogniser missed 20 % of the words after the plain duck, 13 % with `--carve 9` and 9 % with `--carve 15`, for under 1 dB of music. People were not asked.

## 0.6.0 (2027-01-02)

- `mw.py mixcheck` measures left against right (`stereo.lean_db`, `lean_bands_db`) and flags LEAN: one side more than 2 dB louder, or one band more than 5 dB. 84 of 338 AI renders do that, and 6 of 350 released tracks. It takes about two seconds longer for a song.
- `mw.py edit --lean auto` turns the louder side down when the whole mix leans, and warns when it is one part only, where that would push the others over to the other side. With `--start` or `--end` it measures the part that is kept.
- musicwright-produce: the order of work for a mix from stems.

## 0.5.1 (2027-01-01)

- `mw.py seam --bars N` also reads the level change at every bar line inside the loop (`bar_lines`). A seam that changes no more than the others do is the piece's own downbeat, not a bad cut. The verdict itself is unchanged.

## 0.5.0 (2027-01-01)

- New `mw.py carry`: a tune of 3 to 16 notes that a player performs in a game becomes the piece it opens. It harmonises the tune, answers it with a free phrase, and writes a first pass, a loop, a lead-in that swells under the sound effect, a score to edit and the times for the engine. Reads the `.melody.json` of sfxwright 0.37.0, or takes the notes with `--play`.
- Fixed: a sharp in a `.mws` score (`F#4`) was read as the start of a comment, so `mw.py arrange --chords "F#m D"` failed with "cannot read pitch 'F'". A `#` now starts a comment only at the start of a word.

## 0.4.0 (2026-12-31)

- New `sonify.py`: columns of numbers play a synth. `map run.csv --pitch a,b --bright c --hit d` gives one voice per column on the steps of a key, a filter that follows a second value and a plucked note for each event; `demo` does it with a small simulation of drifting blobs. The report checks that every note is in the key and that pitch follows the data.

## 0.3.1 (2026-12-26)

- The notes in two of the ComfyUI workflows were wrong or silent on a trap. "Take one instrument out": only the track_name in the text node counts, and a part that the song lacks comes out nearly silent. "Redo a part of a song": a start or end past the end of the song gives the song back unchanged, with no message. Copy `comfy_nodes/musicwright_nodes` again to get them.

## 0.3.0 (2026-12-25)

- The ComfyUI nodes bring three ready-made workflows: "Cover a song", "Redo a part of a song" and "Take one instrument out", under Browse Templates > musicwright_nodes. Load a song, describe it, Run; its length is read from the file. Copy `comfy_nodes/musicwright_nodes` into `custom_nodes` again and restart ComfyUI to get them.

## 0.2.1 (2026-12-23)

- `mw.py render tune.abc --out tune.wav` replaced a `tune.mid` that stood there, also one that you made yourself. It keeps a MIDI file that `render` did not write, calls its own `tune_render.mid` and says so.
- `mw.py gen` on the ACE-Step server: when a later seed failed, the takes before it were on disk but in no ledger, and the seeds after it were not made. The run goes on, the takes are logged, and `failed` names the seeds that gave nothing. When the server stops answering, the run ends and keeps what it has.

## 0.2.0 (2026-12-23)

- `mw.py loop --intro-from S` writes an intro and its loop into one file with loop points that Unity, Godot 4 and FMOD Studio read. `master`, `edit` and `monobass` keep a file's loop points, and `seam` scores the loop where they join (#229).
- `mw.py master` applies one gain wherever the peaks allow it, so the dynamics stay. loudnorm squeezed every source with a range over 11 LU. `--lra` has no default any more (#229).
- `mw.py join` refuses a part that is too short for its slot, because every later hit would come early. `crossfade_starts_s` names the hits; `crossfade_centres_s` stays as the old name (#229).
- `mw.py seam` reads every channel and finds silence at the seam. `duck` keeps the picture in `.webm` and `.m4v` and the end of the music, of which a FLAC lost up to 1.1 s under a longer voice. `edit` keeps every sample of a plain conversion (#229).
- `mw.py loop` without `--bars` or `--end` runs to the last sample instead of refusing every other file, and takes M4A files (#229).
- A cover picture or a film in the source no longer lands in an `.ogg` or stops an `.m4a`; `measure` reads a film's sound (#229).
- OGG files keep the length of their music, also with ffmpeg 9.1 and with an ffmpeg that has no libvorbis (Homebrew's). `doctor` says when libvorbis is missing (#229).
- `mw.py` gives ffmpeg no standard input: in a shell loop it lost file names, and a `q` cut a file short without an error. No command writes over one of its inputs. Values such as `--pans -0.2,0.25` work before Python 3.14 (#229).
- `mw.py gen` on the REST route: `--cover-noise` and `--no-fsq` for covers, and a `cover_plan` in the reply that says how many steps see the source and warns when a strength does nothing. Turbo runs 8 steps there, not 20 (#219).
- `mw.py gen --task text2music` no longer crashes on ComfyUI recipes (#223).
- musicwright-generate: what to expect from ACE-Step's lego task, and that a LoRA stays on after an unload until the server restarts (#220). musicwright-produce: Ultimate Vocal Remover 6 from the command line, and which separator weights declare a licence (#224).
- musicwright-game: loop points per engine, Web builds, disclosure of delivered music. musicwright-score: movements 12 to 15 s longer than their slots, services that score a video (#229).

## 0.1.78 (2026-12-22)

- musicwright-generate, `style-lora.md`: train ACE-Step 1.5 base and sft models with Side-Step's `fixed` mode. The Gradio tab, the REST server and Side-Step's `vanilla` train every model at turbo's 8 noise levels, so use those for turbo only (#221).
- `style-lora.md` no longer lists a training shift, because no ACE-Step 1.5 trainer reads it. Shift is a generation setting: note it beside the adapter with the model variant and the steps (#221).

## 0.1.77 (2026-12-22)

- `mw.py lora-check` checks the size of split LoKr and LoHa factors, so a 2B adapter no longer passes on XL. It reads PEFT and ai-toolkit files, refuses incomplete adapters and damaged files, and reports `active_layers`, `zero_count` and `broken` (#215).
- musicwright-generate: training XL on a small card, two trainer traps, and Windows memory growth with offload (#215).
- `mw.py render --mp4`: in a long chord progression the small chord names no longer run into each other; each is drawn only where it fits its box.

## 0.1.76 (2026-12-22)

- `mw.py gen` copes with a busy ComfyUI. An unanswered request is asked again (upload, queue, poll and download, not only the poll), and no graph is queued twice. `--timeout` counts for one take, from the start of its render; it used to cover all takes and the time behind other jobs.
- When one seed fails, the takes of the others are kept and logged, and `failed` lists the seed with ComfyUI's reason. It used to end the command with nothing downloaded.
- `mw.py gen --collect` says that a job is lost when the server was restarted. It used to list it as pending for ever.
- The round trip is in the new `scripts/comfy_queue.py`, with its own tests.

## 0.1.75 (2026-12-21)

- `mw.py lyriccheck` failed on every file with faster-whisper 1.2.1 and PyAV 19 ("unexpected keyword argument 'metadata_errors'"). ffmpeg now decodes the take, and a GPU without the CUDA 12 libraries falls back to the CPU instead of failing.
- `mw.py lyriccheck` no longer runs the recogniser's voice filter. That filter is made for speech and dropped the singing: on 14 sung excerpts with a band (1,250 words) whisper large-v3 scored 74% word errors with it and 22% without. Takes scored by earlier versions look worse than they are; score them again before comparing.
- musicwright-generate: research note on running ACE Music v1 Flash without a score, its GGUF files and a first LoRA.

## 0.1.74 (2026-12-21)

- musicwright-compose: FluidSynth 2.6.4 is the floor for other people's MIDI and SoundFont files; two licences corrected; Strudel's AI policy.
- `adaptive.md`: drop a sequenced layer by its notes, not its gain.

## 0.1.73 (2026-12-20)

- Chip-era series, Amiga Paula, the last chip (procwright 0.92.0 `sfx --chip PAULA`, sfxwright 0.29.0 synthesis detail). musicwright-game references/chiptune.md: four-channel tracker layout, hard stereo, sources.

## 0.1.72 (2026-12-20)

- Chip-era series, Sound Blaster (procwright 0.91.0 `sfx --chip SB`, sfxwright 0.28.0 synthesis detail). musicwright-game references/chiptune.md: OPL2 music with 8-bit PCM drums, arranging, sources.

## 0.1.71 (2026-12-20)

- Chip-era series, AdLib OPL2 (procwright 0.90.0 `sfx --chip OPL2`, sfxwright 0.27.0 synthesis detail). musicwright-game references/chiptune.md: 9 two-operator FM channels, rhythm mode, arranging, sources.

## 0.1.70 (2026-12-20)

- Chip-era series, PC speaker (procwright 0.89.0 `sfx --chip PCSPK`, sfxwright 0.26.0 synthesis detail). musicwright-game references/chiptune.md: one timer square, arpeggio harmony, PWM ticks, sources.

## 0.1.69 (2026-12-20)

- Chip-era series, Apple II speaker (procwright 0.88.0 `sfx --chip APPLE2`, sfxwright 0.25.0 synthesis detail). musicwright-game references/chiptune.md: 1-bit music, duet routines, arranging for one speaker, sources.

## 0.1.68 (2026-12-20)

- Chip-era series, C64 SID (procwright 0.86.0 `sfx --chip SID`, sfxwright 0.24.0 synthesis detail). musicwright-game references/chiptune.md: SID voice roles, PWM lead, filtered bass, multiplexed drums, sources.

## 0.1.67 (2026-12-19)

- Chip-era series, Genesis (procwright 0.85.0 `sfx --chip GEN`, sfxwright 0.23.0 synthesis detail). musicwright-game references/chiptune.md: YM2612 FM and PSG voice roles, FM bass, DAC drums, faked echo, sources.

## 0.1.66 (2026-12-19)

- Chip-era series, SNES (procwright 0.84.0 `sfx --chip SNES`, sfxwright 0.22.0 synthesis detail). musicwright-game references/chiptune.md: S-DSP voice roles over 8 sample voices, instrument budget in audio RAM, echo as part of the arrangement, sources.

## 0.1.65 (2026-12-19)

- Chip-era series, Game Boy (procwright 0.81.0 `sfx --chip GB`, sfxwright 0.21.0 synthesis detail). musicwright-game references/chiptune.md: DMG channel roles, wave-RAM bass and lead tables, NR51 stereo habit, Pan Docs sources.

## 0.1.64 (2026-12-19)

- Chip-era series, NES first (owner series; procwright 0.80.0 has the generator, sfxwright 0.20.0 the synthesis detail). musicwright-game: references/chiptune.md (NES channel roles, arpeggio chords, tempo in frames, period-table tuning, sources); SKILL.md routes chip-limited music there and to procwright `sfx --chip NES --preset jingle`.

## 0.1.63 (2026-12-19)

- procwright cross-pollination. `mw.py render` reads procwright's seeded `chords`, `melody` and `rhythm` JSON (or a `{"chords", "melody", "rhythm"}` song file) as a score, so pcg.py output becomes MIDI, audio and a cover source. `render --mp4` writes an H.264+AAC MP4 whose piano-roll video lights each note, drum and chord as it sounds, through `avclip.py` vendored from procwright (0.1.1: skips the text labels, keeping the highlighting, when ffmpeg lacks drawtext, as Homebrew's does) (any input, not only procwright's). `render --twice` is procwright's determinism check for the built-in synth (same score, same bytes). New `mw.py spread` gives the expressive range over several scores and flags samey output. musicwright-compose: SKILL.md and references/notation.md say how.

## 0.1.62 (2026-12-17)

- musicwright-generate: models.md gains a Magenta RealTime 3 row from a measured run on the RTX 5060 Ti through audio.cpp (real time at RTF 0.58-0.69, first audio 0.6 s, about 2.8 GB of VRAM); it is a live-accompaniment model, and for rendered game cues ACE-Step stays the default (R-20261217-1, L-005). No route changed.

## 0.1.61 (2026-12-16)

- musicwright-generate: acestep-rest.md says how to start the REST server with the community ScragVAE decoder, that the choice is fixed when the models load, and how to look at a same-seed pair of decoders (`sheet --max-hz 24000`, `measure --silence-db`; `compare` ends at 16 kHz). From the decoder's model card, whose figures come without a method and are unheard here (R-20261216-3). No recipe or default changed.

## 0.1.60 (2026-12-16)

- `promptlint.py --model flash` lints a prompt for ACE Music v1 Flash, whose format differs from ACE-Step's: the 4,096-character limit and the 20 characters under it where the end of the lyrics is cut, a missing description, a duration past 600 s, lines before the first section tag, an empty chorus tag beside a written one, numbering or emoji in sung lines, a voice named over tag-only lyrics. The ACE-Step checks gave 4,186 warnings on Flash's own 200 examples; this mode gives 1. musicwright-generate: new references/acemusic.md; models.md says ComfyUI has native Flash nodes and a template. Research: musicwright-generate R-20261216-2.

## 0.1.59 (2026-12-16)

- musicwright `promptlint.py` no longer applies the 6-10 syllables-a-line check to a lyric line that holds kana, Chinese characters or Hangul: a line with one English word in it used to be warned on that word alone (all 75 such lines in upstream's 200 examples). musicwright-generate: models.md names the ComfyUI file of the community ScragVAE and the `--set` that swaps it, and a community SFT/turbo merge; acestep.md notes that upstream's Japanese examples keep kanji. Research: musicwright-generate R-20261216-1.

## 0.1.58 (2026-12-15)

- musicwright `mw.py groove`: drum microtiming per step of the bar (kick, snare and hat offsets in ms against a grid fitted to the kick, and swing per pair); musicwright-compose theory.md gains the measured range of a "drunk" snare. Research: musicwright-compose R-20261215-6.

## 0.1.57 (2026-12-15)

- musicwright `gen` on acestep-rest warns what a turbo DiT does with the steps, shift and cfg it is sent: guidance forced to 1.0, steps clamped to 20, and schedules only for 8 steps at shift 1, 2 or 3 (turbo-continuous is exempt). Numbers given as strings through `--set` are read as numbers, and a value that is not a number gets no warning. Research: musicwright-generate R-20261215-5.

## 0.1.56 (2026-12-13)

- musicwright references/cli.md: the render row names VCSL (CC0, WAV and SFZ) as a free instrument source when no SoundFont is installed. Source: harvest note on Leonxlnx/earshot's note credits, licence as checked for sfxwright.

## 0.1.55 (2026-12-13)

- musicwright-score spotting.md: accents go on a few chosen moments rather than every cut; in seven measured launch films hits on cuts were no more frequent than chance. Source: Leonxlnx/earshot docs/launch-video-sound.md (MIT), in our words.

## 0.1.54 (2026-12-12)

- musicwright-generate L-004 and listening.md: caption a game loop as a developing theme with `--sections` and compare takes on short-lag repetition before picking. Because: a "battle loop" demo take that repeated one 2 s figure passed mixcheck and was rejected by ear.

## 0.1.53 (2026-12-07)

- Harvest of the Comfy-Org ACE-Step 1.5 repackage on Hugging Face and ComfyUI's seven ACE-Step 1.5 workflow templates (JSON and file listings only; nothing downloaded or generated). The bundled turbo LoRA workflow and style-lora.md now name the turbo DiT `acestep_v1.5_turbo.safetensors`, the published file (same SHA-256 as upstream's turbo `model.safetensors`), in place of `acestep_v1.5_turbo_bf16.safetensors`: a host that holds the file under the old name needs a rename or `--set`. models.md: template defaults per variant (turbo 8 steps cfg 1, XL SFT 50 steps cfg 7, XL base 50 steps cfg 6, planner settings) and the XL turbo file, which has no recipe. A test keeps the workflow, the documented `mw.py gen` line and the graph `gen` builds in step. Research: musicwright-generate R-20261207-1.

## 0.1.52 (2026-12-05)

- Harvest of the official ACE-Step 1.5 English docs (commit ca1e85f; upstream advice, nothing generated). style-lora.md: official LoKr defaults and the epoch table (about 500 epochs for about 100 songs; our 100-epoch run was far below it), detector-filled bpm/key, a checkpoint audition step; new `scripts/lora_plan.py`. acestep.md / acestep-rest.md / SKILL.md: `use_cot_caption: false` with hand-written captions, `vocal_language`, `infer_method`, bpm as a +-2 anchor, word-only repaint, cfg ignored on turbo, server defaults (mp3, batch 2), `/v1/init` model switching, DCW and LM fields, caption/lyrics limits; models.md: scragvae alternate VAE. New `skills/musicwright/scripts/promptlint.py` with tests.

## 0.1.51 (2026-12-05)

- The size budget counts only what an agent reads. The installed-folder KB row is now "readable markdown in skills/, KB" (.md and .txt under skills/, evals and fixtures excluded; green 500, yellow 800, 389 KB today). Raw installed size, tracked repository size and the largest file under skills/ are info rows: printed, never yellow, red only past an accident ceiling (installed 5 MB, repository 20 MB, any file under skills/ 1 MB). No skill content changed.

## 0.1.50 (2026-12-05)

- musicwright-generate SKILL.md: the References list is one line, since every reference but hosted.md is already linked where it applies (2,541 to under 2,500 tokens). The installed folder (783 KB) and repository (2,816 KB) stay yellow: scripts, ComfyUI nodes and README samples.

## 0.1.49 (2026-12-04)

- musicwright-score `references/spotting.md`: stretch a track about 1% so one beat is a whole number of frames when cues are placed by frame (130 bpm at 60 fps jitters up to 0.46 frames; 128.57 bpm is exactly 28 frames a beat), from the Leonxlnx/tastecode-v0.5-launch-film harvest (MIT, method only).

## 0.1.47 (2026-11-28)

- musicwright-game `references/adaptive.md`, live sequencer: start values for an adaptive mix (intensity smoothing 1 s up and 2.5 s down, stance switch at 0.5 up and 0.25 down, fight-layer gain ramp, fresh gain buses per piece) from the kevintngo repo harvest (lumenwake, MIT; parameters only).

## 0.1.46 (2026-11-23)

- `mw.py gen` warns when a lyric section tag names an instrument or a voice the caption does not, or a vocal tag sits under an instrumental caption. Warning only.
- `mw.py lyriccheck TAKE... --lyrics-file F`: transcribes sung takes with faster-whisper and ranks them by word error rate against the lyrics, with the lines barely heard; `--transcript` scores text from elsewhere. A screen before listening, not a verdict.
- Docs: caption and tag pairs and four lyric checks (compose vocabulary.md); choosing a reference clip (acestep.md); the 3-90 s repaint window, `chunk_mask_mode` explicit and a seam repaint (acestep-rest.md); turbo variants, untested (models.md); lyriccheck before listening (generate SKILL.md).
- Ideas from the ACE-Step 1.5 Tutorial (MIT), written fresh; none tested on a GPU here.

## 0.1.45 (2026-11-22)

- `mw.py fatigue <seconds...>`: plays the tracks in turn over a session with a seeded random rest between songs and prints the music fraction, plays per hour and plays per track. One 230 s track over an hour: 15.7 plays with no rest; with 120-300 s rests, 8.4 plays and 54% music (200 seeded runs). Reason: harvest: a colony sim's adaptive music, 2026-11-22.
- musicwright-game: long-session games should rest music between songs; check with `fatigue`.

## 0.1.44 (2026-11-20)

- Chord symbols play voice-led: each chord after the first takes the close inversion that moves least from the one before, holding shared notes in a fixed register; slash chords keep their named bass; `--root-chords` gives the old root-position blocks. Total motion on eight progressions (I-IV-V-I, I-IV-V7-I, I-V-vi-IV, i-iv-V7-i, ii7-V7-Imaj7, a 12-bar blues, the fixture tune, a slash-bass line): 487 semitones in root position, 115 voice-led.
- `mw.py render --check` adds `chord_fit` (strong-beat melody notes outside the sounding chord symbol; passing and neighbour notes pass, up to a beat long on the half bar) and `cadence` (the last two chords as Roman numerals: closed for V or V7 to I, open for an ending on V, other). On four chorded tunes (three traditional, the fixture): 24 of 24 seeded in-key wrong notes found where key_fit found none, 1 flag on 66 clean strong-beat notes (an appoggiatura); the key_fit half-bar rule alone had flagged 7. Cadence named all four endings V-I closed.
- musicwright-compose: six-note blues scale in scales.md, the 12-bar layout and the three-voice V7 line in theory.md. Surmani, Surmani and Manus, *Alfred's Essentials of Music Theory*, Book 3.

## 0.1.43 (2026-11-20)

- `mw.py mix --pan-keys FILE:SECONDS=PAN,...`: moving pan per file, same form as `--automate` (pan -1..1 on the mix timeline, linear between keys, held outside them, equal power, one gain pair per 10 ms block); replaces `--pans` for that file. Measured on a 440 Hz tone swept -1 to +1 over 8 s: L/R +19.0, +10.2, +5.4, +1.7, -1.7, -5.4, -10.2, -18.9 dB per second; a centred key reads 0.0 dB in every second. `--pans` output is byte-identical to a single constant key. Keyframed source trajectories rendered by code after arXiv:2610.34415 (AMBIT; method from the paper's description, no code).

## 0.1.42 (2026-11-20)

- `mw.py stemcheck MIX STEM [STEM ...]`: does a separation add back up to the mix? Residual (mix minus the sum of the stems) overall and per band, flagged above -15 dB (stems that lost or invented content, the hallucination risk of generative separators); a best single gain so scaled stems are named as a level change; each stem's share of the mix energy; pairwise bleed as envelope correlation, flagged above 0.6. ffmpeg does the sums, so it runs in seconds. Measured on one Demucs htdemucs run (a synthetic song, CPU): residual -32.9 dB, worst band -27.7 dB, a real stem pair 0.18. Mixture consistency as a separation check after arXiv:2610.17821 (FLOMSS; method from the paper's description, no code). musicwright-produce: stems.md points to it.

## 0.1.41 (2026-11-19)

- musicwright-game: unity.md gains per-zone snapshots blended with `TransitionToSnapshots`, snapshot vs exposed parameter, the duck knee fix, costly effects on a return, and ADPCM/PCM for short stingers; adaptive.md notes every playing stem costs DSP (about four on mobile or web). Lanham, *Game Audio Development with Unity 5.X*.

## 0.1.47 (2026-11-28)

- `mw.py slots`: sound slots with candidates and a person's pick; a keep recorded by an agent, model or rule is a default and never ships. Ideas from a game's sound-slot table with a human pick gate.

## 0.1.40 (2026-11-18)

- `.mws` part presets: `kick snare brush rim clap hat openhat shaker ride tom` take step patterns (`x...X...*4`), `pad lead bass keys piano strings harp bells flute pluck organ` need no program. `mw.py arrange --parts kick,shaker,pad,bass,lead --chords "Am F C G"` writes a first-draft `.mws`. The built-in synth gets a sine kick and high-passed hats and shakers.
- `mw.py reverb`: the synthesised-impulse recipe as a command (seeded stereo noise, power-law decay, darkening lowpass, afir with irnorm=2, wet-bus compressor); prints the impulse RT60. Measured on a test phrase: RT60 2.85 s, tail 14 dB under the last bar, silent 2.25 s after; afir's default norm had left the wet path about 43 dB down.
- Size budget: theory.md scales sections to scales.md, mixing.md flag tables to flags.md, three generate cheat-sheet rows to acestep.md (moved whole). Ideas from vitaminclaude/voidstruck (PolyForm Strict; our own words, no code).

## 0.1.39 (2026-11-18)

- `mw.py render` reads `.mws` score text: chord symbols with slash bass (`Am7/G:4`), melody strings (`C4+E4:2 >G4:1 -:1`: + stacks, > slides, - rests) and named parts, to MIDI and audio. musicwright-produce: mixing.md gains a synthesised reverb impulse recipe (seeded noise, power-law decay, falling one-pole lowpass). Ideas from [vitaminclaude/voidstruck](https://github.com/vitaminclaude/voidstruck) (PolyForm Strict; our own words, no code).

## 0.1.38 (2026-11-18)

- musicwright-game: adaptive.md gains Live code sequencer (WebAudio): scale degrees, look-ahead scheduling, tempo and mode from game state, bar-line mode changes; interactive.md notes the layers-only limit is for rendered stems. Idea from robinduckett/boo-mas (no licence; our own words, no code).

## 0.1.37 (2026-11-18)

- musicwright-compose: theory.md Form gains the small-group jazz standard routine (Faulkner and Becker, *Do You Know...?*; book rule, unverified).

## 0.1.36 (2026-11-17)

- musicwright-compose: vocabulary.md gains Vocal delivery words, a soft-to-screaming table with volume and range checks and an effects-to-style list (Sadolin, *Complete Vocal Technique*; book rule, unverified, untested on any model).

## 0.1.35 (2026-11-17)

- `mw.py render --check` lists `bar_lengths` (each inner ABC bar whose summed lengths miss the meter) and `--roll x.png` writes a piano-roll PNG (stdlib). musicwright-compose: sum each bar, one bar per line. musicwright-game: piro as the retro/NES chiptune route. Source: [piropipo](https://github.com/miyo-hime/piropipo).

## 0.1.34 (2026-11-14)

- `mw.py envelopes <audio> --fps N --bands critical|N --json out`: per-frame band energies on critical-band edges (a 4x longer frame for the bands under 200 Hz), 200 ms loudness, onsets, beats and chroma, for music-driven visuals; refuses MP3 unless `--allow-mp3`. Stdlib, with the FFT sped up by NumPy when present. Tests: a sine sweep lights the bands in order, silence stays at zero, click-track beats land within one frame at 30 fps.

## 0.1.33 (2026-11-14)

- musicwright-produce: mixing.md notes roughness from layers inside one critical band and thin quiet playback; ffmpeg.md says stretch stems, not the full mix (Loy, Musimathics; book rules).

## 0.1.32 (2026-11-13)

- `mw.py gen --lora FILE[:STRENGTH]` (repeatable) chains LoraLoaderModelOnly nodes after the model loader of any ComfyUI recipe.
- `mw.py lora-check`: checks an ACE-Step 1.5 LoRA/LoKr adapter (e.g. Side-Step's LyCORIS LoKr) against a ComfyUI DiT by key and shape, and `--install` copies it to models/loras.
- musicwright-generate: references/style-lora.md (train with Side-Step, licence tags, native ComfyUI route) and an API-format turbo + LoRA workflow.

## 0.1.31 (2026-11-13)

- `mw.py render`: tab slides (`/`, a backslash, `s`) and vibrato (`~`) play as one pluck with a pitch-bend glide on their own MIDI channel, with RPN 0 bend range +-12; the built-in synth plays them with a plucked-string model, and `--slide-engine string` uses that model under FluidSynth too.
- musicwright-compose: slide programming rules and slide guitar prompt candidates. musicwright-generate: teaching a model one instrument (LoRA, reference and repaint, melody conditioning, timbre transfer, stems, public-domain rules). musicwright-produce: Rubber Band for pitch shifts.

## 0.1.30 (2026-11-13)

- musicwright-game: layers add density only (go horizontal for tempo, key or urgency), sparse-to-dense layer order with an all-on check, open intro stingers and next-bar switches. From Zdanowicz and Bambrick, *The Game Audio Strategy Guide*.
- musicwright-score: duck under critical lines only, with a narrow 1.7-3 kHz music cut.

## 0.1.29 (2026-11-10)

- musicwright-score: lyric-timing install test in RESEARCH.md (whisper on the full mix, Demucs stem to snap line starts).

## 0.1.28 (2026-11-09)

- musicwright: `mw.py gen` writes provenance into FLAC and OGG takes as Vorbis comments (recipe, model, seed, caption, lyrics, take id), keeping loop tags. Idea from Plenio Music Production System (Apache-2.0).
- musicwright-produce: tagging section in `references/ffmpeg.md`.
- musicwright-score: timed-lyrics note in RESEARCH.md.

## 0.1.27 (2026-11-09)

- musicwright-score: spotting fields, film palette and hit style, from Hill's Scoring the Screen, in `references/spotting.md`.

## 0.1.26 (2026-11-07)

- musicwright-compose: rendering notes with a synth or SoundFont, velocity and register as timbre, legato as one envelope, in `references/symbolic.md`.

## 0.1.25 (2026-11-07)

- musicwright-compose: synth voice caption words in `references/vocabulary.md`.

## 0.1.24 (2026-11-07)

- musicwright-produce: stretch, varispeed and formant notes in `references/ffmpeg.md`.
- musicwright-compose: half and double tempo, quantized triplets in `references/notation.md`.

## 0.1.23 (2026-11-07)

- `mw.py` VERSION matches the plugin again; 0.1.22 shipped with the old number.

## 0.1.22 (2026-11-07)

- musicwright: rules for judging takes with several listeners in `references/listening.md`.
- musicwright-compose: audio by matching in `references/symbolic.md`.

## 0.1.21 (2026-11-07)

- musicwright-compose: rule-based note generation in `references/symbolic.md`.

## 0.1.20 (2026-11-07)

- musicwright-compose: root movement, voicing, modes over a drone and additive rhythm in `references/theory.md`; period electronic sound vocabulary in `references/vocabulary.md`.
- The hub's `references/cli.md` lists `curve`, `diff`, `seam --chords`, `analyze --bpm` and `key_ends`, and `loop --bits`, which 0.1.18 added without it, and `master --shared-gain` from 0.1.17; `tests/check_skills.py` now fails when a command is missing there.

## 0.1.19 (2026-11-07)

- musicwright-score and musicwright-compose: the advice to caption cues under speech with texture words is removed after it failed a blind test.
- musicwright-compose: the lyric form note now gives its blind result, a weak one.
- musicwright-produce: keep `qsin` for fade-outs, `curve=log` is not a log fade, and a 14 kHz roll-off before 128 kbps MP3 with the size of its evidence.

## 0.1.18 (2026-11-06)

- `mw.py diff A B --out F`: writes what changed between two aligned versions as audio, level-matched unless `--raw`, with the residual in dB.
- `mw.py seam --chords`: compares the notes in a loop's last and first second. Reported only, with no threshold until it is calibrated.
- `mw.py analyze --bpm N` passes an expected tempo to librosa as `start_bpm`; `analyze` also reports `key_ends`, the key of the head and the tail.
- `mw.py loop` dithers its 16-bit WAV (triangular) and takes `--bits 24`.
- `gen --recipe acestep-xl-sft-pack --task cover` (or any source task) now says the pack does text to music only and names the recipes that can; the old refusal said ACE-Step recipes do covers in ComfyUI.

## 0.1.17 (2026-11-06)

- `mw.py master a b c --shared-gain`: one gain for several files, no limiter, so the level differences between cues are kept (a blind pair slightly favoured this).
- musicwright-generate: the SFT pack is recommended for calm and combat instrumentals after a wider blind test, and stays off the default.
- musicwright-game: stingers play at once by default, quantising by choice. musicwright-compose: `render` drops MIDI pan.
- musicwright-generate: a chroma or alignment score cannot settle whether a cover kept the tune; judge by ear (Müller).

## 0.1.16 (2026-11-06)

- musicwright-produce: corrects OVER-LIMITED (a louder master is only turned down where a player normalises); why a final can lose to the take; fades after any DAW dynamics; encode from the 24-bit or float master; rate conversion can raise peaks; Spotify Loud limits a -14 master with PLR over 10 dB; asymmetry is not DC; what the 85% section figure means (Braddock, Waddell, Lerch).
- `mw.py analyze` and `pulse` readings: how far to trust a tempo, and false onsets from vibrato. musicwright-compose: polyphonic transcription is a sketch (Lerch).

## 0.1.15 (2026-11-06)

- musicwright-score: hits aim within 2 frames on sharp events and miss late; cues enter at a shift of emphasis and may tail or go hard out; the cue list records treatment and where music stays out; a low-level check after ducking (Karlin and Wright).
- musicwright-produce: corrects the fix for clipping in a source and the `monobass` claim; measure encoded files; section moves on a whole render, placed before the loud entry; the PLR that `linear` needs; tails and heads; reference use; a final play-through (Katz, Senior).
- musicwright-compose and -generate: lyrics counted by stress, what verse, chorus and bridge do in words, a stable and unstable table; records two disagreements, 3-5 focal elements against three and matched line lengths (Pattison, Senior).

## 0.1.14 (2026-11-06)

- musicwright-produce: mixing.md gains reverb and delay by job, a render treated as premixed audio, and a referencing order, from Senior, *Mixing Secrets* (2nd ed.).

## 0.1.13 (2026-11-06)

- New recipe `acestep-xl-sft-pack`, through the optional ComfyUI-AceStep_SFT nodes: one listener preferred it blind on two seeds of one caption. Not the default. `gen` and `doctor` check for its node.
- The YuE2 melody cover now has a listener verdict: the tune carried over and it sounded good, with a faint vocal.
- `mw.py analyze` reports `harmony` (changes per minute, longest one-chord span, top-two share), not flagged and uncalibrated.
- musicwright-game: fixed the intro-then-loop recipe. Cut the intro at S+L, not at S: on real takes the old cut jumped 0.17-0.58 at the join against a typical step near 0.01; the new one stays within about two steps. Stems now get one gain, never a master each.
- musicwright-game: new references/interactive.md (choosing a technique, transitions, stinger kinds, layers, repetition, an implementation check), plus cue rows, game genres and loop types in adaptive.md, from Phillips and Sweet.
- `mw.py gen --recipe yue2-3b-int8 --task cover`: sings new style and lyrics over a melody SheetSage2 transcribes from the source. No listener verdict yet.

## 0.1.12 (2026-11-05)

- Research round two, group 7: acestep.md gains ACE-Step community reports on captions, chords, endings, keyscale and cover; licences.md notes an unanswered rights question.
- Research round two, group 8: the YuE2 melody-cover route and the Stable Audio 3 caption shape.
- Research round two, group 9: corrected the YuE2 memory figure in models.md.
- Research round two, groups 10 and 11: prompting notes for YuE2, Stable Audio 3 and ACE-Step vocals; tempo search for hits; a delay before state changes; cadence, borrowed-chord and sentence notes.

## 0.1.11 (2026-11-04)

- Second-round listening: recipe source notes record that Stable Audio 3 can miss a calm brief, a second kept YuE2 take and the preferred MiniMax Music 3 seed. The extract docs mention one slight leak in the drums. No setting changed.

## 0.1.10 (2026-11-03)

- `mw.py doctor` reports the askwright `ask.py` (`MUSICWRIGHT_ASKWRIGHT`, `askwright` in the studio config.json, or the plugin cache). The sound-test rule now reaches produce, generate, score and compose, after an eval showed the hub-only rule was missed.

## 0.1.9 (2026-11-03)

- The take loop puts sound tests on an askwright page when that plugin is installed, reads the answers back and records them with `mw.py verdict`. Chat stays the fallback.
- RESEARCH.md notes the SongEval run: not adopted.

## 0.1.8 (2026-11-03)

- New recipes from a listener's keeps: `stable-audio3-medium` and `yue2-3b-int8`, through `mw.py gen`. YuE2 needs lyrics and saves its ABC plan beside the take. `doctor` also looks for checkpoints. `mw.py gen --task cover` in ComfyUI now follows the source's semantic hints unless `--strength` is given (behaviour change: the old default was denoise 0.6), after a blind listening pair; the docs lead with ComfyUI for cover, repaint and extract.
- `mw.py gen --task extract` without a caption sends an empty text, where ComfyUI would have read the caption as the word "None". `mw.py curve` no longer prints a zero-length span when two shape points land on one time. The `acestep-rest` recipe's `use` line no longer says ComfyUI lacks the source tasks. Found by the 0.1.7 wiki run.

## 0.1.7 (2026-11-03)

- `mw.py curve FILES --shape 0:-30,20:-18,50%:-14,end:-24 [--absolute]` ranks takes against a target loudness shape for film cues: per-second short-term loudness against the interpolated shape, rms error after the level offset, correlation, worst second and mean error per span. Test added.

- `mw.py gen --recipe acestep-xl-base --task extract --track NAME` runs ACE-Step 1.5 extract inside ComfyUI on the XL base checkpoint, through two nodes (MWAceStep15TaskTextEncode, MWAceStep15ExtractGuider) vendored from ComfyUI_RyanOnTheInside at 52daf66 (MIT) into comfy_nodes/musicwright_nodes/acestep15; the upstream import-time mask patch is left out. New recipe acestep-xl-base; sft recipes refuse extract. Dry-run test.
- `mw.py gen --task cover --hints` covers inside ComfyUI from the source's semantic hints (decoded 5 Hz codes) through a new MWAceStep15CoverGuider node and the vendored extract_semantic_hints (same pack, MIT), at denoise 1; refused with `--strength` or on REST. Dry-run test.

## 0.1.6 (2026-11-02)

- `pulse --threshold adaptive`: a moving-median onset threshold (median plus spread over a 3 s window) for tracks whose level changes; the global threshold missed a quiet intro's hits once a loud section raised it (Lerch, *An Introduction to Audio Content Analysis*, 2nd ed., sec. 9.3.2). Default stays global, so earlier readings hold. Rows say which threshold ran. Test added.
- `analyze` reports `key_margin` (top key profile score minus the runner-up) and `runner_up_relation` (relative, parallel, fifth), and flags `KEY-AMBIGUOUS` under 0.05 (Lerch sec. 7.5.2: Krumhansl profiles score near keys close together). Test for the relation helper.

Earlier unreleased work, now in 0.1.6:


- `gen --task cover|repaint` on the ACE-Step ComfyUI recipes: uploads `--src` to ComfyUI and runs cover as LoadAudio -> VAEEncodeAudio -> KSampler at denoise 1 - strength (default 0.4), repaint through the new AudioLatentRepaintMask node shipped in `skills/musicwright/comfy_nodes/` (checked on the host first). Measured on the PC: a 10-20 s repaint of a 30 s take in 35 s, source kept outside the window (0.99-1.00). Three tests on the fake server.
- Generate: listen for a known tune before releasing any cue, not only after a reference or cover (Hands-On Generative AI ch. 9).
- `fluidsynth` key in the studio config.json, read after `MUSICWRIGHT_FLUIDSYNTH` (as `soundfont` already was), with a test.
- `gen --no-wait` logs each queued ComfyUI job as a `queued` ledger row (recipe, caption, seed, prompt id); `gen --collect DIR` downloads, measures and logs the jobs that have finished, reports the pending ones and logs failed ones once. `--no-wait` on the REST route is now an error. Three tests.
- `mixcheck` and `compare` read integrated loudness and true peak from the file as it is, like `measure`: a mono file read 3 dB low in true peak (-13.5 against -10.5 dBTP) because the stereo layout spread back up the filter graph. After the padded retry the short-term contour drops the seconds that reach into the padding. Test added.

## 0.1.5 (2026-11-01)

- Compose: a "Rhythm and groove" section in theory.md (DeSantis, *Making Music*: unequal loop lengths, the 3+3+2 backbone, groove offsets and ghost notes, silence or a bed between notes, breadth before depth), the strategies the 2026-10-22 book pass had left out.

## 0.1.4 (2026-11-01)

- Book learnings (Foster, Generative Deep Learning 2e, ch. 11; approved by the owner): `render --check` adds `key_fit`, the pitch-class histogram against the declared (or estimated) key with out-of-key notes on strong beats listed and short passing notes allowed, with tests. Compose: MIDI and ABC header rule (key and time signature) and events over grids for triplets, repeated notes and dynamics. Generate: temperature ladder and melody-copy check rows, and an ACE-Step control map (global, per section, per stem).

## 0.1.3 (2026-10-25)

- Fixes found by the 0.1.2 wiki verification: on ffmpeg builds that abort with `best_input` (static 7.0.2), `mixcheck` and `compare` still measure the padded copy for bands, stereo and contour, but take integrated loudness and true peak from the original file, since the padding's silence lowered loudness (a 3.5 s 44.1 kHz tone now reads -21.8 LUFS on 7.0.2 and on 9.0.1). `mixcheck` `duration_s` is the file's length, not a count of whole-second blocks (3.5, not 4). `pulse` sets `tempo_bpm`, `grid_deviation` and `grid_chance` to null when it says `none`.

## 0.1.2 (2026-10-25)

- Fixes found by the 0.1.1 wiki verification: `mixcheck` and `compare` no longer stop on ffmpeg builds that abort with `Assertion best_input >= 0` (static 7.0.2) when a file does not end on a whole second at 48 kHz (44.1 and 8 kHz inputs among them): mw.py pads a copy to whole seconds and measures again. `seam` reads the level jump from a robust line through the window levels at the seam, so a loop cut on a kick over a swelling bed reads clean (3.5 dB before, about 1.3 now) while a real level step still reads as a seam. `pulse` reports `onset_rise_db` and says `none` when onsets rise under 1 dB (a swelling tone with no beat was called steady at 120 bpm).
- Correction to 0.1.1 below: the six `MAINTENANCE.md` pointers took the installed skills from 446 KB to 422 KB when they were added; tracks 11, the 0.1.1 fixes and these fixes brought the total to 450 KB (`scripts/budget.py`, yellow).

## 0.1.1 (2026-10-23)

- Listening checks (blind, matched level; decisions 2026-10-23-listening-checks): REPEATS is no longer a flag, `repetition.share` is still reported (a bed at 0.98 sounded less stuck than one at 0.13); TUNING-GAP fires over 30 cents, not 15 (a layer 27.6 cents off was heard as in tune; now 0 of 14 real layers); BRIGHT reads as a fatigue pointer (a take at -7.6 dB was slightly tiring, not harsh); the density section-tag advice is marked as not shown to help on one pair.
- Fixes: `--host` without `http://` works; `seam` no longer calls a loop that starts on a drum hit a level jump; `master` with only `--lufs`/`--tp` is named `custom`, and its dynamic-mode warning no longer blames peaks on a source with no loudness range; `new` refuses an unknown `--preset`; `verdict` fails on a missing file and records an unlogged take by its stem; `gen` through ComfyUI says when it sent the recipe's bpm and key and that MiniMax Music 3 ignores `--bpm`/`--key`.
- Docs: seam ratio 2 or less is clean; argument errors exit 2 with usage on stderr; `created` in the music.json table.
- Also in this release, from the Unreleased list of tracks 8, 9 and 11:

- `mw.py analyze` (librosa, still optional) reports tuning against A440 (offset, spread and trend over 10 s windows), each later file's tuning gap from the first, the share of the track that repeats an earlier 8 s block, and with `--sections` the section boundaries in seconds and bars (an automatic count, a number, or tag names). Flags OFF-A440, DRIFT, REPEATS and TUNING-GAP, set on 111 AI renders and 11 human recordings; rates in musicwright-produce's references/mixing.md. Tempo and key are unchanged.
- `mw.py mixcheck`: one ffmpeg pass gives each band's level against the whole, peak-to-loudness ratio, a short-term loudness contour, stereo correlation, mono-fold loss and low-end width, with flags (OVER-LIMITED, FLAT, MUDDY, BRIGHT, MONO-LOSS, LOW-WIDE, and BELOW-RANGE with `--lowest NOTE`). Thresholds set on 78 real AI renders, rates in musicwright-produce's references/mixing.md. `mw.py compare take ref` sets two files side by side.
- `mw.py preview`: loudness-matched copies for listening, `--blind` (shuffled take_A, take_B and a key file), `--as phone` and `--as quiet`. The hub's take loop hands these over instead of the raw takes.
- `mw.py monobass` (Linkwitz-Riley crossover, lows to mono); `mw.py mix --shelves` and `--automate` (per-file high shelf and gain envelopes); `mw.py master --peak` (gain-only pre-master, no limiter) and an `lra_hint` per loudness preset.
- `mw.py render --check` gives melody hints per line (leap share, returning rhythm), calibrated on public-domain tunes against random walks.
- Craft from Oltheten, *Mixing With Impact*, and DeSantis, *Making Music*: fixes for AI renders (produce), melody, harmonic rhythm, arrangement and endings and a five-field reference (compose), section tags that say who plays and a stop rule (generate), a "Tired of" list (curate), never-repeating beds and layers by subtraction (game), a presence check for cues under dialogue (score).
- Notation: `mw.py render` plays ABC, ASCII guitar and bass tab, MusicXML and MIDI (FluidSynth and a SoundFont when installed, otherwise a built-in sketch synth) and checks bar lengths; `mw.py notate` converts between ABC, MusicXML, MIDI and tab; `mw.py transcribe` turns a recording into MIDI, ABC, MusicXML or tab (librosa pyin for one instrument, basic-pitch for several), with a level gate and a range filter. The readers and writers are standard-library Python in `scripts/notation.py`. musicwright-compose owns the route (Step 4, references/notation.md).
- `mw.py pulse` (is there a beat: onsets, inter-onset spread, autocorrelation, grid fit) and `mw.py answer` (does a layered part sit in the lead's rests), both standard library.
- Recipe `acestep-rest-lego`: one part added to a kept take on the 2B base checkpoint, kept by a listener with the part ducked under the lead.
- Adding a part is a step in musicwright-generate; the REST reference names the server version that fixes base-model noise (DCW) and the measured VRAM per model.
- `mw.py mix`: layer stems with per-file gain, offset and pan into one file, with aligned stems.
- `mw.py gen --task cover|repaint|lego|complete|extract --src F --track T`: work from existing audio on the ACE-Step REST server (lego, complete and extract need a base checkpoint); the source is uploaded and the planner is turned off so the new part hears it.
- `mw.py duck` keeps the music's length when the key is shorter, and `--stem` writes the ducked music alone.
- master, edit, join, loop, duck and sheet create a missing `--out` folder; gen validates before creating one and no longer creates it on dry runs; the REST route sends `--cfg`, `--steps`, `--shift` and `--set`, and lists options it cannot use.
- Game cues from the level plan (musicwright-game, after Rogers, *Level Up!*): the cue list comes from a beat chart or `LEVEL-PLAN.md` when there is one; new cue types mystery, warning, chase and a villain motif; rules on rotating two tracks per area, energy for action cues, the title piece, silence as an event, stinger direction and a visual twin for cues that carry information.
- Six skills' `MAINTENANCE.md` files point at the hub's identical copy, which takes the installed skills from 446 KB to 420 KB.

## 0.1.0 (2026-10-17)

First release.

- Seven evergreen skills: musicwright (hub: brief, route, the take loop for an agent that cannot listen, the project contract), musicwright-generate (models, licences, captions, seeds, fixing takes), musicwright-compose (theory, motifs, prompt vocabulary, notes-first routes), musicwright-produce (loudness, mastering, formats, stems, mixing fixes), musicwright-game (seamless loops, layers, stingers, Unity import), musicwright-score (spotting, hit points, movements, ducking under dialogue) and musicwright-curate (verdicts, taste, lessons, recipes).
- `mw.py` (standard-library Python 3.9+, needs ffmpeg): doctor, new, gen (ACE-Step 1.5 XL and MiniMax Music 3 through ComfyUI, the ACE-Step REST server; `--dry-run` prints the graph or payload), measure (LUFS, LRA, true peak, head and tail silence, clipping), sheet (spectrogram and waveform contact sheet), master (two-pass loudness to a preset), edit, join (crossfades on hit points), loop (bar-exact, tail crossfaded into head, OGG loop tags), seam, duck (under dialogue or a video's sound, remuxing the video), analyze (tempo and key with librosa), verdict, ledger and note.
- Four generation recipes in `recipes.json` and eight loudness presets in `loudness.json`, each with its source.
- `tests/check_skills.py` (structure, companions, manifests, recipes and presets, links, public-safety guards), `tests/test_mw.py` (every command on synthetic audio, `gen` against a fake local host) and `scripts/budget.py`; CI on Ubuntu, macOS and Windows with ffmpeg.
- Research notes of 2026-10-17 in `ai-docs/research`.
