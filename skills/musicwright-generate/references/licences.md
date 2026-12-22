# Licences, ownership and disclosure (checked 2026-10-17; not legal advice)

## Who owns AI music

- US Copyright Office (Part 2, 2025-01-29): purely AI-generated material is not protectable;
  prompts alone are not authorship; human selection, arrangement and changes can be. The Supreme
  Court declined Thaler v. Perlmutter on 2026-03-02.
- So "you own the output" in a model licence (ACE-Step, Stability, Suno paid) is a contract term
  with the vendor, not a copyright the user can enforce. Human-written lyrics, human edits and
  arrangement are where protectable authorship lives. Keep the ledger: it documents the human part.

## Model terms at a glance

| Model | Commercial use of outputs | Conditions |
|---|---|---|
| ACE-Step 1.5 (MIT) | yes | README warns about stylistic similarity; check originality, disclose AI use. Users ask about a "proof of human creation" output clause (discussions #1256, #1364, no maintainer answer by 2026-11-05); the repository, model cards and Space licence read that day are plain MIT without it. Check again before a commercial release |
| MiniMax Music 3 | yes under USD 20M revenue | show "MiniMax-Music3" in the product UI; disclose AI content |
| YuE2 | individuals yes, companies need a licence | CC BY-NC 4.0 weights with a creator permission |
| YuE2 cover of a recording (`--task cover`) | not cleared by that permission | the melody reader, SheetSage2, is plain CC BY-NC 4.0 and the permission does not name it. ACE Music v1 Flash covers use the same reader. For work that may be sold, cover with ACE-Step 1.5 (MIT) or ask the authors |
| HeartMuLa-oss-3B | yes | Apache 2.0 weights and codec |
| MuLaCover | no | CC BY-NC 4.0 weights, and its model licence extends that to the outputs; the Apache 2.0 on its repository covers the code only |
| Stable Audio 3 | yes under USD 1M revenue | Stability Community Licence; Enterprise above; the Gemma Terms of Use bind its text encoder |
| DiffRhythm 1.2 and 2 | no | Apache 2.0 weights, but both load the CC BY-NC 4.0 MuQ-MuLan style encoder |
| Demucs stems | unclear | MIT code; no clear licence on the weights. ACE-Step `extract` is MIT |
| MusicGen | no | CC BY-NC 4.0 |
| Lyria | per Gemini API terms | SynthID watermark stays in the audio |
| ElevenLabs | paid plans | not film, TV or studio games without Enterprise |
| Suno | paid tiers, within the download cap | remixes non-commercial; free tier personal only |

A route is as free as its strictest weight. Before anything that may be sold, list every weight file the route
loads (codec or VAE, text or style encoder, melody or lyric reader, stem separator, LoRA) and read the licence on
each one's own card. Take the list from the loader code, since a card rarely names its helpers: a
model family, and the repository's licence badge, can say Apache 2.0 while one member is non-commercial
(R-20261222-6).

## Platform rules

- **Steam**: the Content Survey covers AI content that ships with the game and is consumed by
  players, sound included. Pre-generated music: describe it.
- **YouTube**: disclose realistic AI content, including AI music that is the focus of a video,
  with "AI use" in Studio.
- **Spotify**: supports DDEX AI credits; removes tracks that imitate another artist's voice
  without permission; filters spam and mass uploads.
- **Deezer**: tags AI tracks; demonetises fraud-linked streams.
- **Distributors**: DistroKid accepts with disclosure; CD Baby rejects fully AI works; TuneCore
  takes licensed-model output (re-check each help centre at release).
- **EU AI Act Art. 50**: disclosure duties from 2026-08-02; machine-readable marking of synthetic
  audio provisionally from 2026-12-02.

## Disclosure lines (fill in and store in music.json `disclosure`)

- Game store: "Music was generated with <model> (<licence>) from prompts written by <studio>,
  then selected, edited and mixed by <studio>."
- Video description: "Music: AI-generated with <model>, edited by <name>."
- MiniMax Music 3 in a product: include the text "MiniMax-Music3" where users see credits.
