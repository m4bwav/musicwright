# Chiptune: writing music a real chip can play

Series (owner, 2026-12-19): one chip at a time, generic only (no game themes, characters or ripped samples). procwright generates seeded, limit-checked material (`pcg.py sfx --chip NES --preset jingle --mp4 j.mp4` writes a fanfare on all four NES channels and proves no register value breaks the chip); sfxwright's references/chip-era.md has the per-voice synthesis detail. This page is the arranging side.

## NES (Ricoh 2A03): four voices, fixed roles

| Channel | Usual role | Arranging notes |
|---|---|---|
| pulse 1 | lead melody | 50 % or 25 % duty; switch duty between sections for colour; vibrato by per-frame period wobble after the attack |
| pulse 2 | harmony, counter-line or echo | a diatonic third or sixth below at 25 % and 3-5 volume steps quieter; or the lead delayed 2-3 frames and quieter for a fake echo; sound effects steal it |
| triangle | bass | no volume: articulate by gaps (cut the last frame of each note), not by dynamics; sounds an octave lower than a pulse at the same period |
| noise | drums | short period + mode 0 = hat, mid period with fast decay = snare, triangle pitch drop = kick; 93-step mode for metallic hits |

Chords with two pulses: arpeggiate. Cycle root-third-fifth every frame (60 Hz) or every second frame on one pulse and the ear hears a chord; keep pulse 2 for the line that matters.

Tempo is in frames: a row is a whole number of 60 Hz frames, so 150 BPM eighths are 12 frames and odd tempi round. Swing by alternating row lengths (7/5).

Tuning: 11-bit periods detune the top octaves by 15-20 cents; keep leads under about C7 or accept the colour. The 90 Hz and 440 Hz output high-passes thin the bass: write the triangle an octave higher than a modern bass part would sit if it must be heard on small speakers.

Loops for games: same rules as references/loops.md; channels stop cleanly at the frame the loop point sits on, so no crossfade is needed.

Sources: NESdev Wiki APU pages (https://www.nesdev.org/wiki/APU); Blargg, NES APU Sound Hardware Reference (2004), https://www.nesdev.org/apu_ref.txt. Next chips: Game Boy, SNES, Genesis, C64 SID, PC/AdLib, Amiga.
