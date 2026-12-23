# Chiptune: writing music a real chip can play

One section per chip, generic only (no game themes, characters or ripped samples). procwright generates seeded, limit-checked material (`pcg.py sfx --chip NES --preset jingle --mp4 j.mp4` writes a fanfare on all four NES channels and proves no register value breaks the chip); sfxwright's references/chip-era.md has the per-voice synthesis detail. This page is the arranging side.

**Write the notes, do not prompt for the audio.** For NES music, models that write notes (MIDI or the chip's own code) beat a model that writes sound, and the codecs that audio models are built on reproduce chip music worse than other music (arXiv 2611.38394, November 2026). An audio model's "8-bit" take is a colour, not something the chip can play.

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

## SNES (S-DSP): eight sample voices with echo

| Voice | Usual role | Arranging notes |
|---|---|---|
| 0-1 | lead and counter-melody | the instrument is a BRR sample, so pick a timbre (strings, brass, flute, synth lead) instead of a duty; ADSR per instrument shapes articulation |
| 2 | bass | a short looped cycle (sine, saw, slap) low in the mix; keep it out of the echo |
| 3-5 | chords or pads | three voices make a triad; slow attack ADSR for pads, or arpeggiate on one voice to free the others |
| 6-7 | drums and sound effects | noise snare/hats share the one noise clock; drivers reserve one or two voices for sound effects, which steal from the music |

Echo is part of the arrangement: a 48-128 ms delay with some feedback and a lowpass FIR on the lead and pads gives the console's hall; leave bass and kick dry. Everything (driver, sequence, every instrument sample and the echo buffer at 2 KB per 16 ms) shares 64 KB of audio RAM, so a long echo means fewer or shorter samples; period scores kept instruments as short loops. Output is 32 kHz through Gaussian interpolation, so mixes are soft at the top: brighten samples a little rather than adding hiss. Generic instruments only: make samples procedurally (additive cycles, synthesized noise) and never lift them from games.

## Genesis / Mega Drive (YM2612 FM + SN76489 PSG): six FM voices and three squares

| Voice | Usual role | Arranging notes |
|---|---|---|
| FM 1-2 | lead and counter-melody | brass, e-piano, bell or synth-lead patches; the patch (algorithm, feedback, operator ratios) is the instrument, swap patches between sections for colour |
| FM 3 | bass | the slap or picked FM bass is the era's signature: algorithm 0 or 1 chain, fast modulator decay; keep it busy, it drives the groove |
| FM 4-5 | chords, pads, or doubling | two-voice harmony or a detuned doubled lead; FM chords eat channels fast, so arpeggiate on PSG instead |
| FM 6 | drums (8-bit PCM DAC) or FM | most drivers play kick/snare samples here; use samples you made |
| PSG 1-3 | arpeggios, echoes, harmony | plain squares, often a delayed quieter copy of the lead as a fake echo |
| PSG noise | hats and cymbals | white or periodic; short bursts each eighth |

FM is bright and the Model 1 board's low-pass (near 3.4 kHz) rounds it off, so mixes favour mids; the console has no echo hardware, so period scores faked echo with a delayed PSG copy. Generic patches only: build your own FM patches and drum samples.

Sources: Plutiedev, YM2612 registers and PSG (https://plutiedev.com/ym2612-registers , https://plutiedev.com/psg); SMS Power, SN76489 (https://www.smspower.org/Development/SN76489). Seeded Genesis jingle: procwright `sfx --chip GEN --preset jingle`.

## Commodore 64 (SID): three voices and a filter

| Voice | Usual role | Arranging notes |
|---|---|---|
| voice 1 | lead | pulse with a slow pulse-width sweep (PWM) for the shimmering C64 lead; vibrato and portamento by frame |
| voice 2 | bass | sawtooth or pulse through the resonant low-pass; cutoff sweeps per note are the signature |
| voice 3 | drums plus harmony or arpeggio | multiplex: a noise burst for a frame or two on the beat, then back to a triangle harmony or a fast arpeggio chord |
| filter | shared by routed voices | one filter for all: route the bass, sweep the cutoff; the 6581 and 8580 sound different (6581 darker, uneven) |

Three voices force fast arpeggios for chords and drums stolen from a melodic voice; ring mod and hard sync give bells and growls without extra channels. Generic tunes only.

From notes to a file a C64 plays (one maker's report of 2026-12-22, not tried here): a MIDI file with three single-note tracks → [ChiptuneSAK](https://github.com/c64cryptoboy/ChiptuneSAK) (MIT, installed from source because the pip package lacks the instrument files) → a GoatTracker song → `gt2reloc song.sng song.sid`. Music on all three voices leaves none for sound effects, and a tune timed for PAL runs about 20% fast on NTSC.

Sources: MOS 6581 SID datasheet; Commodore 64 Programmer's Reference Guide, chapter 4; reSID (https://github.com/libsidplayfp/resid). Seeded SID jingle: procwright `sfx --chip SID --preset jingle`.

## Apple II: one bit, two voices at most

| Voice | Usual role | Arranging notes |
|---|---|---|
| single tone | melody alone | the CPU makes every edge, so music stops the game; staccato phrases with short rests read best |
| duet lead | melody | two 8-bit counters in one loop (XOR of two squares); keep the lead under about 750 Hz or it detunes by most of a quarter tone |
| duet bass | root and fifth | an octave or more below; the XOR adds rough sum and difference tones, part of the sound |

No volume and no percussion channel: accent by note length and pulse width, fake drums with a few frames of noise between notes. Generic tunes only.

Sources: Apple II Reference Manual (1979); Jim Sather, Understanding the Apple II (1983); Paul Lutus, Electric Duet (1981). Seeded Apple II jingle: procwright `sfx --chip APPLE2 --preset jingle`.

## IBM PC speaker: one timer square

| Voice | Usual role | Arranging notes |
|---|---|---|
| timer square (8253 channel 2) | melody | f = 1193182 / divisor, tuned within 2 cents; full volume, hard note ends, so leave a short gap between notes |
| arpeggio | chords | cycle root, third and fifth every 1/60 s on held notes; the classic one-voice way to suggest harmony |
| PWM samples | drum ticks, effects | a few frames of noise played as 6-bit PWM between notes; the CPU is busy meanwhile |

No volume: accent by length, register and arpeggio density. Generic tunes only.

Sources: Intel 8253/8254 datasheets; IBM PC Technical Reference (1981). Seeded PC speaker jingle: procwright `sfx --chip PCSPK --preset jingle`.

## AdLib (YM3812 OPL2): nine 2-operator FM voices

| Voice | Usual role | Arranging notes |
|---|---|---|
| FM channels 1-6 (9 without rhythm mode) | lead, harmony, bass, pads | two operators each: brightness from the modulator level, timbre from the MULT ratio and the four waveforms; F-number + block tuning within a few cents |
| rhythm mode (channels 7-9) | drums | kick, snare, tom, cymbal, hi-hat from one register; costs three melodic channels |
| feedback-7 FM | noise effects | the only noise outside rhythm mode |

Thinner than 4-op Genesis FM: double a lead in octaves on two channels for weight. Generic tunes only.

Sources: Yamaha YM3812 Application Manual; Ad Lib Programmer's Guide (1987). Seeded AdLib jingle: procwright `sfx --chip OPL2 --preset jingle`.

## Sound Blaster 1.x/2.0: OPL2 music plus one 8-bit PCM channel

| Voice | Usual role | Arranging notes |
|---|---|---|
| OPL2 FM, all 9 channels | lead, harmony, bass, pads | as AdLib; rhythm mode is no longer needed, so all nine stay melodic |
| DSP 8-bit PCM (one stream) | sampled drums, stingers, speech | one sample at a time (a new one cuts the old); rate by time constant, up to about 23 kHz on DSP 1.xx/2.00; plan drum hits so they do not overlap |

Put the kick and snare on the DAC and keep the hat on FM or drop it: one PCM stream cannot play two drums at once. Generic tunes only.

Sources: Creative Labs, Sound Blaster Series Hardware Programming Guide; Developer Kit for Sound Blaster Series (1993). Seeded jingle: procwright `sfx --chip SB --preset jingle`.

## Amiga Paula: four sample channels, the tracker layout

| Voice | Usual role | Arranging notes |
|---|---|---|
| channel 0 (left) | lead | looped single-cycle or longer instrument samples; period >= 124 caps the top note, so shorten the loop for high leads |
| channel 1 (right) | harmony, arpeggio chords | trackers fake chords with fast 3-note arpeggios (effect 0xy) on one channel |
| channel 2 (right) | bass | long loops sound smoother; volume 0..64 per 50 Hz tick |
| channel 3 (left) | drums | one-shot kick, snare and hat samples share the channel; effects steal a channel from the music |

Hard stereo (0 and 3 left, 1 and 2 right) is part of the sound: lead and drums on opposite sides from harmony and bass. The LED filter (on or off) changes brightness. Use generated or your own samples only. Generic tunes only.

Sources: Commodore-Amiga, Amiga Hardware Reference Manual, 3rd ed. (1991), chapter 5 "Audio Hardware". Seeded jingle: procwright `sfx --chip PAULA --preset jingle`.

Sources: NESdev Wiki APU pages (https://www.nesdev.org/wiki/APU); Blargg, NES APU Sound Hardware Reference (2004), https://www.nesdev.org/apu_ref.txt; Pan Docs Audio pages (https://gbdev.io/pandocs/Audio.html , https://gbdev.io/pandocs/Audio_Registers.html). Seeded GB and SNES jingles: procwright `sfx --chip GB|SNES|GEN|SID|APPLE2|PCSPK|OPL2|SB --preset jingle`; SNES sources: fullsnes SNES APU (https://problemkaputt.de/fullsnes.htm), SNESdev wiki S-DSP (https://snes.nesdev.org/wiki/S-DSP_registers).
