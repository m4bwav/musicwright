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

## Game Boy (DMG APU): two pulses, a wave table, noise

| Channel | Usual role | Arranging notes |
|---|---|---|
| pulse 1 | lead | 12.5/25/50 % duty; its hardware sweep gives free pitch bends and drum-like zaps; sound effects usually steal pulse 1 or 2 |
| pulse 2 | harmony or counter-line | a third or sixth below, 25 % duty, about 6 volume steps quieter; or an echo of the lead |
| wave | bass, or a second lead with its own timbre | pick one 32 x 4-bit table per song section (triangle or sine = round bass, 25 % square = punchy bass, saw = brass lead); only 4 output levels, so articulate with gaps, not fades; rewriting the table mid-note clicks |
| noise | drums | high clock (small s) = hats, mid with fast decay = snare, 7-bit width for metallic or tonal hits; kick = a fast pitch drop on the wave or pulse channel |

Stereo: each channel can go left, right or both (NR51); a period habit is lead centre, harmony one side, drums alternating, so headphones hear width the handheld's mono speaker never did. Tempo is in ~59.73 Hz frames, like the NES. Wave-RAM bass sits lower and fuller than the NES triangle; mix it down a level step against small speakers.

Sources: NESdev Wiki APU pages (https://www.nesdev.org/wiki/APU); Blargg, NES APU Sound Hardware Reference (2004), https://www.nesdev.org/apu_ref.txt; Pan Docs Audio pages (https://gbdev.io/pandocs/Audio.html , https://gbdev.io/pandocs/Audio_Registers.html). Seeded GB jingles: procwright `sfx --chip GB --preset jingle`. Next chips: SNES, Genesis, C64 SID, PC/AdLib, Amiga.
