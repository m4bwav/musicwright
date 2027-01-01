# Learnings: musicwright

Procedural lessons for [SKILL.md](SKILL.md). Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md (LEARNINGS-FORMAT). Retired entries go to LEARNINGS-ARCHIVE.md with a reason.

Write an entry the moment a real signal happens: a user correction, the same error twice, a discovered workaround, an environment fact, a stated preference, a failed test or a failure in use. Check existing entries first, by meaning (`evergreen.py search "<the lesson>" --kinds learnings` finds near-duplicates in every registered unit): add / update / retire / none. Trigger and Hypothesis are required. Promote after three confirmations; retire when harmful > helpful.

## Active

### L-cover-length · 2026-11-18 · `cover-length-sticks-across-sources`
- Trigger: on a ComfyUI server, an acestep-xl-sft cover whose source had another length than the source of the cover before it failed in KSampler: "Sizes of tensors must match ... Expected size N", with N the earlier source's frames (25 a second). `--duration` did not help.
- Hypothesis: the server keeps the earlier source's length with the loaded model.
- Rule: free the server before a cover with a source of a new length: POST `{"unload_models": true, "free_memory": true}` to its `/free` address. Padding the new source to the old length works too. Always pass `--key` on a cover; without it the request says C major.
- Evidence: one failing pair on 2026-11-18, cured both ways; not tried on a later ComfyUI.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-18

### L-transcribe-stems · 2026-11-19 · `transcribe-stems-not-mix`
- Trigger: an electronic track was re-arranged for acoustic instruments from a pyin lead of the full mix and one diatonic chord per bar. The listener's verdict: "melody lost", "sour a lot". Chroma cosine to the original 0.59, 21% of the frames under 0.5.
- Hypothesis: a mix hides the tune from a single-pitch tracker, and one chord per bar is too coarse.
- Rule: split first (Demucs htdemucs_6s, about 36 s on a GPU), transcribe each stem with basic-pitch, and give those notes unchanged to the new instruments: the top line of "other" as the lead, the rest soft, the bass stem as the bass. Compare the render with the source by L2-normalised chroma cosine before anyone listens.
- Evidence: the same track scored 0.80 to 0.82 that way, with no frame under 0.5.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-19

### L-held-notes · 2026-11-27 · `basic-pitch-retriggers-held-notes`
- Trigger: basic-pitch split held notes of a synth stem into quick hits of the same pitch (349 of 1,013 lead notes came again within 0.17 s). On plucked voices the listener heard "the same note right after it's played" and rejected the take.
- Hypothesis: the onset detector fires again on the synth's own movement within one note.
- Rule: before rendering, join a note into the one before it when both have the same pitch and it starts within about a quarter beat of that one's end. The chroma cosine drops a little after the join, because there are fewer notes; that is no sign of a worse take.
- Evidence: one track, 2026-11-27; a joined take has not been judged by ear yet.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-27

### L-stemcheck-thresholds · 2026-11-20 · `stemcheck-thresholds-from-one-demucs-run`
- Trigger: building `mw.py stemcheck` (arXiv:2610.17821 harvest), thresholds needed a real separator. One Demucs htdemucs run (uvx demucs, CPU, 8 s) on a 20 s song made with `mw.py arrange` + `render --synth builtin` (a real recording was not used): residual -32.9 dB overall, bands low -27.7, mid -41.7, high -30.9 dB; best gain 1.0003. The built-in synth bass landed in `other`, so `bass` and `vocals` held only leakage (-43 and -44 dB) and their envelopes correlated 0.94 with each other; the one real pair (drums/other) scored 0.18. Synthetic stems: clean -141 dB; an invented 1 kHz tone -4.9 dB (mid band -1.1); a 30% bleed moved one pair from -0.10 to 0.40.
- Hypothesis: Demucs stems sum to within about -28 dB per band, so -15 dB keeps over 10 dB of margin; envelope correlation is a weak bleed proxy that only crosses 0.6 for heavy bleed, and near-silent stems must be left out of bleed pairs.
- Rule: keep -15 dB residual and 0.6 bleed as defaults; pass `--bleed 0.35` to catch a 30% leak; skip bleed pairs with a near-silent stem (done in code). Re-check both on real songs from Demucs, RoFormer and a generative separator before trusting a bleed flag.
- Scope: skill · Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-20

### L-guitar-slide-bends · 2026-11-13 · `no-slide-or-bend-in-render` (fixed in 0.1.31)
- Trigger: tab slides rendered as new plucks with no bend; a slide line faked outside the plugin (own MIDI channel, glide from up to 2 semitones on the GM +-2 range, eased-in vibrato) and a numpy string model with one pluck and a glide won a blind A/B against sampled slides, while recorded samples won for plain plucks.
- Hypothesis: a re-pluck and the +-2 default bend range are what make sequenced slides sound fake; a continuous glide hides a synthetic pluck.
- Rule: render slides with `mw.py render` (0.1.31+: one pluck, RPN 0 = +-12, bend curve; `--slide-engine string` for the model) and keep recorded samples for picked notes. No listener verdict on the 0.1.31 render yet.
- Scope: skill · Status: active · helpful 1 · harmful 0 · last_confirmed 2026-11-13

### L-blind-preview-leaks-key · 2026-11-12 · `blind-preview-prints-gains-in-input-order`
- Trigger: `mw.py preview --blind` shuffles file names but prints `previews[].gain_db` (and the files keep their own durations and peaks), so an agent that passed a quiet draft and a loud take could tell which letter was which (+12.4 dB could only be the -34 LUFS draft).
- Hypothesis: the gain list is printed in input order.
- Rule: the listener stays blind, so the test holds, but say on the page that matching revealed the order and keep any guess unnamed. Fix idea: with `--blind`, print gains sorted by size without take names.
- Scope: skill · Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-12

### L-sampled-beats-additive · 2026-11-12 · `recorded-plucks-beat-additive-model`
- Trigger: in four blind, loudness-matched A/Bs of fingerstyle pieces the listener picked a GM SoundFont draft (FluidSynth + GeneralUser GS) over an additive string model every time, though the model had won for a slide line.
- Hypothesis: plain picked notes and chords expose a synthetic pluck; a continuous glide hides it.
- Rule: for plucked guitar start from recorded samples; keep a model for what samples cannot do (slides, bends past 2 semitones). An SFZ library with plain key zones, velocity layers and random round robins plays fine from a ~150-line numpy sampler, no sfizz needed.
- Scope: skill · Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-12

### L-meta-steel-guitar · 2026-11-12 · `meta-steel-guitar-raw-files-need-trim-and-levelling`
- Trigger: Meta Steel Guitar v1.0.0 (CC0, facebookincubator/Meta-open-sound, 375 WAVs, six strings fret by fret, 3 velocity layers) measured before use: plucks start 0-46 ms in (median 24 ms); levels per string and layer scatter 2.4-4 dB; the soft layer is louder than medium on 37 of 125 notes; medium falls 10 dB from low E to B; a render measured 8 dB under a GM steel patch at 2-5 kHz.
- Hypothesis: raw one-take sample sets are unedited.
- Rule: index the library first (onset, level), trim to onset, even levels per string and layer, rebalance strings before judging it. Cleanest-licensed steel-string set found as of 2026-11-12. No listener verdict yet.
- Scope: skill · Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-12

### L-damped-last-chord · 2026-11-12 · `measure-does-not-see-a-damped-last-chord`
- Trigger: a sampler that stopped each note at its written length also stopped the last chord; in five guitar renders the level fell 20 dB within half a second, 5.3 s into the final chord, and `measure` and `mixcheck` raised no flag.
- Hypothesis: they report tail silence, not how the music got there.
- Rule: for a rendered piece that must end (not loop), measure the last chord's decay (onset to 30 dB under the body; largest drop between quarter-second frames) and let final notes ring their natural length.
- Scope: skill · Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-12

### L-velocity-scatter-layers · 2026-11-12 · `random-velocity-scatter-crosses-sample-layers`
- Trigger: a +-4 random velocity humanise pushed 4 of 532 notes over a layer boundary (97 on Meta Steel Guitar); one became the file's peak by 3 dB and cost 3.8 dB of peak-to-loudness.
- Hypothesis: scatter near a layer boundary picks a different, harder recording by chance.
- Rule: count notes per velocity layer after humanising; a layer holding under ~2% of notes is an accident, so clamp the scatter at the boundary and write hard plucks on purpose.
- Scope: skill · Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-12

### L-loop-fold-tail · 2026-11-12 · `render-from-notes-loops-by-folding-the-tail`
- Trigger: `mw.py loop` crossfades a cut tail into the head; for pieces rendered from notes a circular render is exact. `mw.py seam` read "check by ear" on two such loops only for its level figure (0.5 and 5.0 dB), which was a composed downbeat after a held note.
- Hypothesis: the seam's level change means little unless compared with the file's other bar lines (49 of 57 and 5 of 63 changed more).
- Rule: for note-rendered loops render the bars plus a few seconds, add the ring-on after the last bar onto the first bars and any pickup onto the end, master three copies end to end and keep the middle; judge the seam's level change against the other bar lines with `mw.py seam --bars N`. Two passes of one render are not the same waveform (random plucks, chorus): a loop taken from the second pass needs its end crossed into what stands before its first sample, as `mw.py carry` does.
- Evidence: 2027-01-01, `carry`: the last sample of a second pass missed the one it should continue from by 0.19 of full scale; 30 ms of crossfade brought it under 0.002. This entry was not read first, and the comparison was done again by hand, so it became an option.
- Scope: skill · Status: active · helpful 0 · harmful 0 · last_confirmed 2027-01-01

### L-006 · 2026-10-25 · A workaround that changes the input must not feed the numbers it changes
- Trigger: the 0.1.2 wiki run on static ffmpeg 7.0.2 found the padded retry reading a 3.5 s 44.1 kHz file at -9.1 LUFS against -8.9 unpadded on 9.0.1, and `duration_s` 4 for 3.5 s; the 0.1.2 retry test used a whole-second fixture, where padding adds nothing.
- Hypothesis: the padded half second of silence falls inside gated loudness blocks and lowers the integrated value; the per-second block count rounds the length up.
- Rule: when a copy is altered to dodge a tool bug, take every number the alteration touches (loudness, peak, length) from the original; test the workaround on an input it actually alters.
- Evidence: after the fix the same file reads 3.5 s, -21.8 LUFS, -21.1 dBTP on 7.0.2 (padded retry) and on 9.0.1; test_retries_on_the_best_input_abort now runs a 3.5 s 44.1 kHz file; three mutations caught; suite 97 tests on 9.0.1 and on 7.0.2 under WSL
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-25

### L-005 · 2026-10-23 · Read a seam's level at the seam, and check onsets are hits before calling a beat
- Trigger: the 0.1.1 wiki verification found `seam` reading a loop cut on a kick as "check by ear" (3.5 dB) and `pulse` calling a swelling tone with no beat "steady" at 120 bpm, though the 0.1.1 tests passed; the test kick was too short to show either.
- Hypothesis: a median over half a second measures a swell's slope times a quarter second, not a jump; the level envelope of a steady tone ripples, so a rising tone yields evenly spaced onsets of a few tenths of a dB that autocorrelate like a beat.
- Rule: fit a robust line (Theil-Sen) to the 50 ms levels each side and compare the two lines at the seam; in `pulse`, take the median rise over an onset and call it no pulse under 1 dB. Build test fixtures from the case that failed in use, not a simplified one.
- Evidence: the kit's loop read 1.29 dB (clean); a 2:1 level step still reads -12 dB; onset rise 0.41 dB on the swelling tone against 2.4 to 27.6 dB on 52 real renders and 6.5 on the kick take; tests test_loop_cut_on_a_kick_over_a_swelling_bed_is_clean, test_a_real_level_step_is_still_caught, test_swelling_tone_has_no_pulse; five mutations caught
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-23

### L-004 · 2026-10-23 · A blind key must not sit in the folder the listener opens
- Trigger: in an eval run, the agent asked for blind copies saw `preview --blind` write the key into the listening folder, moved it out by hand and said the tool should not put it there.
- Hypothesis: a key beside the copies is one click from the listener, which undoes the blind test.
- Rule: write the key beside the folder (`<folder>_blind_key.json`), never inside it; say where it is and not to open it before the ranking.
- Evidence: T-20261023-1 (produce action-3, run 1); test_preview_matches_loudness_blind_and_phone checks the folder holds only the copies
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-23

### L-003 · 2026-10-23 · Fold the lows to mono with a crossover, not by subtracting a low-passed side
- Trigger: the first `mw.py monobass` subtracted the low-passed side signal from each channel. On a real render with wide lows it moved the low-end correlation from -0.46 to -0.75, wider than before.
- Hypothesis: the low-pass filter shifts phase, so the part subtracted no longer lines up with the side signal it should cancel.
- Rule: use a Linkwitz-Riley crossover (two Butterworth stages a side): the high-passed left and right plus the low-passed mid in both channels. Measure low-end width only over content within 30 dB of the loud passages, or a faint residue reads as wide bass.
- Evidence: four real renders went to 0.88-1.0 at 160 Hz and 0.96-1.0 at 200 Hz; the subtraction version fails test_monobass_centres_the_lows_and_leaves_the_rest (mutation check)
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-23

### L-002 · 2026-10-17 · Rank takes on intruding parts first; a silent tail is a trim, not a defect
- Trigger: three solo-flute takes. The sheet flagged a low drone in one (the listener rejected it: "bass a flute can't make"), and the agent ranked a clean take first and a take with a 19 s silent tail second. The listener preferred the second, and asked about faint percussion in it.
- Hypothesis: listeners judge the melody and anything that breaks the brief (extra instruments); a quiet ending is fixed by trimming, so it should not cost a take its place.
- Rule: when ranking from sheets, order by (1) parts the brief excluded, (2) melodic line and phrasing, (3) the ending; mention a silent tail as a trim, not a fault. Ask the listener about faint percussion or bass in a solo, since the sheet shows breaths and tonguing as small vertical marks.
- Evidence: listener verdicts 2026-10-17 (keep, reject), sheet in the README
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-17

### L-001 · 2026-10-17 · ffmpeg filter graphs are not portable across versions: keep sample arithmetic in Python
- Trigger: the first CI run (2026-10-17) failed on Ubuntu's ffmpeg 6.1 while ffmpeg 9 on Windows passed: positional `atrim=a:b` meant start:starti there (loops one crossfade too long); `amix` with `duration=shortest` ended early, and with `longest` the following `concat` refused the stream. Homebrew's ffmpeg had no libvorbis.
- Hypothesis: filter option order and amix/concat buffering changed between ffmpeg releases; builds differ in encoders.
- Rule: name every filter option; do sample-exact work (crossfades, seams) on raw float samples in Python and use ffmpeg only to decode and encode; check `-encoders` before choosing libvorbis.
- Evidence: PR #1 (four CI rounds), C-20261017-2
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-17
