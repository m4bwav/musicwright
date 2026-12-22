# Research: musicwright

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs and their evidence in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The first research pass is in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Routing music work for agents: brief, route, the take loop for an agent that cannot listen, mw.py, the project contract. Tier `fast`. Last refresh 2026-10-17; next due per `evergreen.json`.

## Current understanding

- An agent cannot hear: every music workflow that works (oaustegard's listening-to-music, bitwize's QC gate) renders, measures and shows a picture, then asks a person. The take loop (several seeds, sheet, numbers, verdict) is the core of this hub. Confidence: high (R-108, R-141 in ai-docs research 02).
- Spectrogram sheets separate takes well on what they can show: a solo line versus an added drone, trailing silence, loudness. Tested on three 60 s flute takes on 2026-10-17: the sheet flagged a low drone under one take and a 19 s silent tail on another.
- The local default for making audio is ACE-Step 1.5 XL through ComfyUI (MIT); MiniMax Music 3 is the second local engine; hosted APIs (Lyria 3.5, ElevenLabs) cost money and carry plan limits.
- CLI first, MCP optional: a stdlib script with one JSON object per command works from any agent (pattern from Producer Pal and TwelveTake, R-117, R-119).
- Seamless game loops are covered poorly by other tools (R-123), so mw.py loop and seam are a differentiator.

## Open questions

- Whether a learned audio-quality scorer adds useful signal for ranking takes. Partly answered 2026-11-02 (ai-docs research 04): Audiobox Aesthetics CE agreed with the owner on both large gaps among nine judged flute files and was noise on slight ones; PQ got the reject wrong. Coarse pre-sort only, not in mw.py; recheck with ten or more judged takes. SongEval untried. Answered for SongEval 2026-11-03 (research 04): run against 20 judged files, it got two of four clear pairs backwards and mostly follows the kind of audio (songs with vocals score highest), so it is not used; no learned score ranks takes here.
- Whether an MCP wrapper over mw.py is worth its install cost.

## Search plan

Four tracks; every refresh runs at least one query on each, scoped to the time since the last refresh.

Subject:

- `"AI music" agent workflow 2026`, `"music generation" "claude code" OR "agent skill"`
- ComfyUI release notes (github.com/comfyanonymous/ComfyUI releases) for audio nodes; forum: github.com/comfyanonymous/ComfyUI/discussions

Tooling:

- `path:SKILL.md "music agent"` on GitHub code search, sorted by recently updated; `npx skills find "music agent"` and skills.sh weekly installs
- `https://registry.modelcontextprotocol.io/v0/servers?search=music agent`; fallback `"music agent" mcp server site:glama.ai OR site:pulsemcp.com`
- `"music agent" skill OR plugin OR "mcp server" 2026 site:github.com`; supersession sweep `"music agent" skill deprecated OR archived 2026`

Practice:

- `"claude code" OR codex OR cursor "music agent" "my workflow" 2026`; hn.algolia.com `search_by_date?query=music agent`
- Reddit r/aimusic, r/WeAreTheMusicMakers, r/gamedev RSS (reading through RSS only)

Testing:

- `"music" agent evaluation listening OR spectrogram OR "audio QC" 2026`
- `SongEval OR "Audiobox Aesthetics" music quality metric`

Best sources: ai-docs research 00-02 (first pass), ComfyUI releases, the repos named in references/tools.md. Noisy: SEO 'best AI music generator' listicles and scraped directories.

## Findings log

### R-20261218-1 · 2026-12-18 · Quiet check: Lyria 4 (handled in -generate), Lacuna Music MCP plus skill
- Summary: Engine picks unchanged; Google's hosted pick moved to Lyria 4 and Lyria RealTime closed 2026-12-15 (musicwright-generate R-20261218-1). ComfyUI v0.46 to v0.49 (2026-11-18 to 12-15), no audio-node change found; discussions quiet for audio. Tooling: Lacuna Music (hosted API) publishes an SDK, CLI, MCP server and an Agent Skill; live-coding-music-mcp (formerly strudel-mcp-server) updated November 2026; neither replaces the local route, note only. Practice: nothing new. Testing: nothing new.
- Track: subject, tooling
- Sources: https://github.com/comfyanonymous/ComfyUI/releases, https://mcpservers.org/servers/www-lacuna-fm-docs-mcp, https://aistudio.google.com/docs/music-generation
- Magnitude: 0.2
- Applied: none (note only)

### R-20261120-1 · 2026-11-20 · Refresh: two music MCP options, no engine change

- Summary: tooling: Mubert ships a hosted MCP server (one HTTP endpoint, 21 tools, licensed tracks; OAuth fails in `claude -p` and Agent SDK runs), and DJ Claude is a Claude Code plugin with an MCP server that teaches agents Strudel for live code music. Both are options, not replacements: paid/hosted or live-coded, while the hub's local render-measure-ask loop stands. Subject: ACE-Step 1.5 XL now has official Comfy hub workflows; cover/repaint still not in core ComfyUI per the docs. Practice and testing: nothing new.
- Track: tooling, subject
- Sources: mubert.com/blog/?p=6026; mcpmarket.com/tools/skills/dj-claude-music-context; comfy.org/hub/workflows/ace-step-1-5xl-base-text-to-music-536dc32faee1; docs.comfy.org/tutorials/audio/ace-step/ace-step-v1-5
- Magnitude: 0.2
- applied: none (note only)

### R-20261103-1 · 2026-11-03 · Quiet check

- Summary: no new music agent skills or MCP servers (an 'acestep-docs' docs-reading skill on aggregators only); no ComfyUI audio node changes since 2026-10-17. Testing: CMI-RewardBench v2 shows LLM judges under 80% agreement with people, supporting the hub's render-measure-ask loop. Practice: nothing new.
- Track: tooling, practice, testing
- Sources: arxiv.org/html/2603.00610v2; github.com/comfyanonymous/ComfyUI releases
- Magnitude: 0.05
- applied: none

Newest first. `Track` is subject, tooling, practice, or testing.

### R-20261213-1 · 2026-12-13 · VCSL as a free instrument source for render
- VCSL (Versilian Community Sample Library) is CC0 1.0 with no credit asked: single-note WAV recordings plus SFZ instruments (orchestral, folk, percussion). Licence file checked 2026-12-02 for sfxwright's rights table; a 2026-12-13 harvest found a project building its instrument notes from it. Magnitude: small (a source pointer for the SoundFont route in references/cli.md).

### R-20261017-2 · 2026-10-17 · Sheet test on real takes
- Summary: mw.py sheet on three ACE-Step XL flute takes (2026-10-17) showed one clean solo line, one take with a low drone band from about 20 s, one with a 19 s silent tail; mw.py measure agreed (tail silence, gaps). Confirms the sheet as the agent's ranking signal, with a person's ear as the verdict.
- Track: testing
- Sources: local run 2026-10-17
- Magnitude: n/a (initial)
- Applied: C-20261017-1

### R-20261017-1 · 2026-10-17 · First pass: four research reports (existing practice, models, agent tools, fundamentals)
- Summary: Agent tools for music split into DAW bridges (Ableton, REAPER, Logic MCP servers), code music (Strudel, mostly AGPL), hosted generator wrappers, and a few render-and-measure skills. None covers the generate, judge and finish loop with a memory of the listener's taste. The hub is built on that gap. Details and sources: ai-docs/research/02-agent-tools-and-workflows.md (R-101 to R-149).
- Track: tooling
- Sources: https://github.com/oaustegard/claude-skills, https://github.com/bitwize-music-studio/claude-ai-music-skills, https://news.ycombinator.com/item?id=47999656
- Magnitude: n/a (initial)
- Applied: C-20261017-1

### R-20261218-3 · 2026-12-18 · Don't CLAP: Are Music-Text Models Bag-of-Words?
- Summary: Swapping one property between two instruments in a caption (timbre, lead vs accompaniment, order of entry) is not detected reliably by any of four contrastive music-text models, and an audio-language model's edge rests mostly on text priors. CLAP scores do not capture attribute binding. For musicwright: do not rank takes for prompt faithfulness by CLAP score when the prompt binds attributes to instruments; check those bindings by listening or stem separation.
- Track: subject
- Sources: https://arxiv.org/abs/2609.30540
- Magnitude: minor
- Applied: none (note from the institutions backfill, technique-harvest candidates/inst-2026-backfill-b1-keepers.json)

### R-20261218-2 · 2026-12-18 · ARRANGE: Agentic Skills for Layering Vocals
- Summary: Adding vocals to a piano recording is split into agent skills with readable intermediate artifacts (a Score Canvas of notes, syllables, pronunciation) and composer approval checkpoints; deterministic scripts validate and apply edits. Typed local edits reached 0.83-0.98 exact-change correctness versus 0.33-0.69 for whole-plan rewriting across five LLMs. For musicwright: make revisions as typed, script-validated local edits to an inspectable score, not regenerate-the-whole-plan prompts.
- Track: subject
- Sources: https://arxiv.org/abs/2611.29283
- Magnitude: minor
- Applied: none (note from the institutions backfill, technique-harvest candidates/inst-2026-backfill-b1-keepers.json)

### R-20261219-1 · 2026-12-19 · Don't Judge a Song by Its Label: AI Disclosure and the Evaluation of Music
- Summary: Three German survey experiments: the same music is rated lower when labelled AI-generated. For musicwright: expect a disclosure penalty when releasing AI music; judge takes blind.
- Track: subject
- Sources: https://doi.org/10.65864/d4gev0vh93
- Magnitude: minor
- Applied: none (note from the institutions backfill, technique-harvest candidates/inst-2026-backfill-b2-keepers.json)

### R-20261220-1 · 2026-12-20 · Genre Bias or Aesthetic Perception? Identifying and Mitigating Shortcut Learning in Music Evaluation
- Summary: SongEval-trained aesthetic scorers learn genre as a shortcut for quality. For musicwright: compare automatic music scores only within a genre.
- Track: subject
- Sources: https://arxiv.org/abs/2607.13903
- Magnitude: minor
- Applied: none (note from the institutions backfill, technique-harvest candidates/inst-2026-backfill-b3-keepers.json)
