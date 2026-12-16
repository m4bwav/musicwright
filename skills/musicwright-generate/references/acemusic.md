# ACE Music v1 Flash (its own `acemusic` program, or ComfyUI's template)

<!-- harvestwright: ace-music-v1-flash https://github.com/ACE-Music/ACE-Music-V1-Flash tier - 2026-12-16 -->
Read 2026-12-16: upstream's docs, agent skill and request code at commit 1ee1691 (0.3.0), ComfyUI's tutorial and
template, and counts over upstream's 200 example prompts (R-20261216-2). Nothing was generated or heard here: there
is no recipe, no listener's verdict and no `mw.py gen` route yet. Licence and hardware: [models.md](models.md).

## Where it runs

- **`acemusic`** (desktop app, command line, a service on this computer only, default port 23765):
  `acemusic run "description" --lyrics-file L --duration S --seed N -o take.flac --json`. Over HTTP, `POST
  /api/sessions` takes `caption`, `lyrics`, `duration`, `seed`, `bpm`, `keyscale`, `timesignature`; poll
  `GET /api/sessions/{id}` until `status` is `complete`, then `GET /api/sessions/{id}/flac`. Upstream ships an
  agent skill for the command line (`skills/acemusic`). Exported files are loudness-matched to -16 LUFS, so
  `mw.py measure` reads the matched level, not the model's.
- **ComfyUI** (template "ACE Music V1 Flash: Text to Music", `audio_ace_music_flash`): one checkpoint,
  `ace_music_v1_flash_int8_convrot.safetensors` (6.92 GB, Comfy-Org/ACE-Music-V1-Flash) in `models/checkpoints`.
  Nodes: `AceMusicFlashGenerateABC` (score and plan), `TextEncodeAceMusicFlash` (shown as Generate Music),
  `EmptyAceMusicFlashLatentAudio`, then KSampler at 15 steps, cfg 1, `ab3`, `simple`. Text to music only: the
  graph takes no reference audio and has no retake, repaint or stems. The duration is a ceiling (60 s in the
  template, up to 600).
- Either way the takes are files: run the hub's take loop on them (`mw.py sheet`, `lyriccheck`, `verdict`).
  A tool offered to others that uses the weights must show "ACE Music" (models.md), so a `mw.py` route is the
  owner's call.

## The prompt is not an ACE-Step prompt

The language model reads the description and the lyrics, writes a plan (tempo, key, metre, length, language and
its own rewrite of the description), then an optional ABC score, then the music tokens. The renderer follows
the plan's description, not yours: read the plan before rewording a prompt that missed (`acemusic show ID
--json`, or the ABC node's plan output), and fix it with `acemusic plan` or `plan_caption` when it drifts.

| | ACE-Step 1.5 ([acestep.md](acestep.md)) | Flash |
|---|---|---|
| Section tags | one modifier a tag | several arrangement notes after a dash, `[Chorus - Full Band, Stacked Harmonies]`: 1,525 of the 2,189 tags in its 200 examples |
| Tempo, key, metre | fields only; 0 of 200 example captions carry a BPM | words in the description are a hint (34 of 200 carry a BPM); to fix them set `bpm`, `keyscale` ("F# minor"), `timesignature` (beats a bar) over HTTP or in the plan |
| Vocalizations | stretched vowels are often ignored | written out (`Aaaaah`, `Na na na`); backing vocals in parentheses (72 of 200) |
| Repeats | | sings only what is written: all but 2 of the 155 sung examples with two or more chorus tags write lines under each |
| Sections | | every example's lyrics open with a tag; a tag with no lines is an instrumental passage |
| Length | 6-10 syllables a line, lyric-rate | no duration given: the plan picks one from the amount of lyrics; lines of even length, none very long |

- Limits: a description is required. Description and lyrics over 4,096 characters together are refused. The
  language model's prompt adds 20 characters of headings and is then cut at 4,096 without a word, so keep the
  two to 4,076: upstream's own example 020 (4,084) loses the last 8 characters of its lyrics. The renderer reads
  the first 512 tokens of the plan's description and the first 2,048 tokens of the lyrics.
- Instrumental: leave the lyrics empty, or give tags only. With tags only the language model is told
  `[Instrumental]` and never sees them; only the renderer does. Upstream's guide says such a list sets the order
  of the sections: unheard, and the code gives it less to work with than the guide implies.
- Description: what a listener hears (genre, voice, instruments, mood, production), 29 to 597 characters in the
  examples, median 346; an English description with lyrics in the song's language is upstream's safe choice.
- Lint: `python skills/musicwright/scripts/promptlint.py --model flash --caption "..." --lyrics-file L
  [--duration S]` checks the limits, lines before the first tag, a chorus tag left empty beside a written one,
  numbering or emoji in sung lines, and a voice named over tag-only lyrics. The ACE-Step checks are off in this
  mode: on Flash's own 200 examples they gave 4,186 warnings and left none clean.

## Covers, retakes, scores

- A Flash cover follows the source's ABC score and takes everything else from the description; it needs
  SheetSage2 to transcribe a recording (the user's install, gated, about 2.7 GB, CC BY-NC 4.0). The vocal line can
  move by octaves and the whole score by semitones. Transcription mistakes carry into the cover.
- The same service covers with ACE-Step 1.5 from the recording itself, the job `mw.py gen --task cover` does.
- `acemusic retake ID --at 30` keeps the first 30 s and writes the rest again with a new seed.
- `--abc` writes the score first and saves it as ABC (MIDI and MusicXML through converters); `mw.py render` and
  `notate` read ABC. An edited score goes back with `--score`.
- Try a few seeds before rewriting a prompt that is nearly right.

## Vendor's numbers (self-reported, unheard)

On its own 200 prompts upstream reports a SongBench mean of 6.782 against 5.899 for ACE-Step 1.5 XL, and a sung
phoneme error rate of 0.0907 against 0.1213: automatic metrics, its own prompts, every model without guidance.
The local default order stays until a listener compares takes in blind pairs (`mw.py preview`).
