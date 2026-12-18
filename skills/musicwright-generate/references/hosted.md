# Hosted music services (checked 2026-10-17; Mubert, Artlist, arena 2026-11-02)

Paid calls need the user's go-ahead: say the price first. Prices and terms move; re-check the
linked pages before relying on them.

| Service | Route | Price | Terms that matter |
|---|---|---|---|
| Google Lyria 4 (Gemini API recommended model since 2026-12-15) | Gemini API `lyria-4`; about 45 s to 5 min, 48 kHz MP3 or WAV | USD 0.10 a request, each edit turn included | SynthID watermark plus C2PA provenance metadata; stem and section editing turns |
| Google Lyria 3.5 | Gemini API `lyria-3.5` (still the model for image input); up to about 3 min; `response_format` for WAV | USD 0.08 a song | SynthID watermark on all output; artist voices and copyrighted lyrics blocked; no iterative editing |
| Lyria 3 Clip | `lyria-3-clip-preview`, always 30 s | USD 0.04 a clip | as above |
| Lyria RealTime | `lyria-realtime-exp` (shut down 2026-12-15; Google's open-weights Magenta RealTime is the local follow-on) | gone | was experimental, instrumental only; BPM 60-200, density, brightness, scale |
| ElevenLabs Music v2.5 | API `music_v2_5`, official skill and MCP | USD 0.15 a minute | commercial on paid plans, but film, TV and studio games need Enterprise; stems, inpainting |
| MiniMax Music (hosted) | API, official MCP | about USD 0.15 a song (secondary source) | API terms |
| Mureka | web, prepaid API | about USD 0.045-0.05 a song (secondary) | paid plans royalty-free |
| Suno v6 | web app only | Pro USD 8, Premier USD 24 a month | no public API: never automate it; downloads capped (Pro 20, Premier 60 a month); remixes non-commercial; Suno may fingerprint files (users reported in October 2026 that uploads of their own recordings and public-domain carols were flagged as copyrighted; do not count on uploading source audio); stream-ripping banned; Warner deal (2025-11) promises licensed models in 2026, UMG and Sony talks stalled (FT, 2026-04) |
| Mubert | API v3 (Company_ID + License_Token), 150+ channels | API plans, not published | vendor says royalty-free with sub-licensing on API and Enterprise plans; loops and streams more than songs |
| Artlist AI music | web AI Toolkit, runs Google Lyria 3 | Artlist subscription | commercial use per plan; prompt = genre + mood + instruments + tempo + structure + use case |
| Udio | web app | | downloads disabled since 2025-10-29; licensed platform not launched as of 2026-11 (deals: UMG 2025-10, Warner 2025-11, Merlin, Kobalt, NMPA 2026-06; Sony none) |

Pages: https://ai.google.dev/gemini-api/docs/music-generation, https://ai.google.dev/gemini-api/docs/pricing,
https://elevenlabs.io/pricing/api, https://elevenlabs.io/music, https://suno.com/pricing,
https://suno.com/legal/terms.

Outside ranking: Artificial Analysis Music Arena v1.1 (blind votes, instrumental and vocals boards,
https://artificialanalysis.ai/music/leaderboard/instrumental). Instrumental on 2026-11-02: Suno v6 1148,
Mureka V9.5 1084, Lyria 3 Pro 1080, Lyria 3.5 1078, Eleven Music 1021, Stable Audio 3 Large 1014,
MiniMax Music 3.0 1000; ACE-Step and YuE are not ranked. Use it to pick a hosted model, never as a
verdict on a take.

When a user brings a Suno or Udio track: treat it as audio to finish (musicwright-produce), check
which plan made it (free tier is personal use only), and keep the plan and date in the ledger.
