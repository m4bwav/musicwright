# ffmpeg recipes

Verified with ffmpeg 9.0.1 on Windows on 2026-10-17 unless marked. mw.py wraps most of them;
these are for one-offs and for reading what mw.py does.

```bash
# loudness summary only
ffmpeg -hide_banner -nostats -i in.wav -af ebur128=peak=true:framelog=verbose -f null - 2>&1 | grep -E "^\s+(I|LRA|Peak):"

# two-pass normalise (pass 1 prints JSON; paste its values into pass 2). Set LRA above the source's own range (up to 50 in
# ffmpeg 9, 20 in older ones) or it squeezes the piece; the summary must say "Normalization Type: Linear"
ffmpeg -hide_banner -nostats -i in.wav -af loudnorm=I=-14:TP=-1:LRA=11:print_format=json -f null -
ffmpeg -y -i in.wav -af loudnorm=I=-14:TP=-1:LRA=11:measured_I=<input_i>:measured_TP=<input_tp>:measured_LRA=<input_lra>:measured_thresh=<input_thresh>:offset=<target_offset>:linear=true:print_format=summary -ar 48000 -c:a pcm_s24le out.wav

# strip leading and trailing silence, short fade in, fade out (here for 12 s left after the strip: st is that length minus d)
ffmpeg -y -i in.wav -af "silenceremove=start_periods=1:start_threshold=-60dB,areverse,silenceremove=start_periods=1:start_threshold=-60dB,areverse,afade=t=in:d=0.01,afade=t=out:st=11:d=1" out.wav

# formats
ffmpeg -y -i in.wav -c:a flac out.flac
ffmpeg -y -i in.m4a -ss 12.5 -t 30 cut.wav              # -ss after -i: before an M4A it starts up to 1,024 samples late
ffmpeg -y -i in.wav -c:a libvorbis -q:a 6 -metadata LOOPSTART=0 -metadata LOOPLENGTH=480000 out.ogg
ffmpeg -y -i in.wav -c:a libmp3lame -q:a 2 out.mp3      # distribution only, never loops
ffprobe -v error -show_entries stream_tags -of compact out.ogg   # read loop tags back
ffmpeg -y -i in.wav -af aresample=resampler=soxr -ar 48000 -c:a pcm_s24le out.wav   # better resampling (needs libsoxr)

# analysis bundle
ffmpeg -hide_banner -nostats -i in.wav -af silencedetect=n=-60dB:d=0.2 -f null - 2>&1 | grep silence_
ffmpeg -hide_banner -nostats -i in.wav -af astats=measure_perchannel=none:measure_overall=Peak_level+Peak_count+Flat_factor+DC_offset -f null - 2>&1 | grep -E "Peak|Flat|DC"
ffmpeg -hide_banner -nostats -i in.wav -af "pan=mono|c0=0.5*c0+0.5*c1,ebur128=framelog=verbose:dualmono=true" -f null - 2>&1 | grep -E "^\s+I:"
ffmpeg -y -i in.wav -lavfi "showspectrumpic=s=1200x400:legend=0:fscale=log:stop=8000" spec.png

# duck music under a voice: mw.py does it. A plain sidechaincompress stops when either file ends: the music breaks off with a shorter
# voice, and loses its last second or so under a longer one. mw.py pads both sides and ends with the longer file
python mw.py duck music.wav --under voice.wav --out mix.wav

# crossfade two parts (8 s + 8 s with a 2 s fade gives 14 s)
ffmpeg -i a.wav -i b.wav -filter_complex "acrossfade=d=2:c1=qsin:c2=qsin" ab.wav

# time-stretch 3% without pitch change (quality past about 5% untested)
ffmpeg -i in.wav -af "atempo=1.03" out.wav
```

Stretching: `atempo` changes length and keeps pitch. A speed change (`asetrate`, varispeed) moves pitch and length together, so a tempo-matched take made that way is also in a new key. After a stretch, listen to the drum hits: smeared or doubled attacks, or a washy, distant sound, mean the stretch went too far. Shifting a vocal's pitch by resampling moves its formants too (chipmunk up, giant down); small shifts pass, and damage grows fast toward an octave. From Roads, The Computer Music Tutorial 2e, ch. 31; not measured on generated music. With stems, stretch each stem and remix rather than the full mix: phase-vocoder smear grows with dense, fast-changing material (Loy, *Musimathics* vol. 2, ch. 10; book rule, unverified).

For real pitch shifts use Rubber Band (the `rubberband` CLI, R3 engine `-3`), not resampling, Audacity or librosa's `pitch_shift`: `--formant` keeps a voice or instrument body in place, and `--pitchmap`/`--timemap` move or bend pitch and timing along a file (placing cut slide-guitar notes on a melody, for instance). Keep shifts within 3-4 semitones of the source. Audacity is for auditioning and manual clean-up; its scripting pipe needs the GUI open. ffmpeg's `rubberband` filter exists only in builds compiled with it.

`afade`'s default curve is linear (`tri`); `qsin` gives equal-power fades. Use it for fade-outs too:
in a blind test at 3 s and 15 s on two pieces, one listener picked `qsin` all four times over `hsin`
and faster-falling log shapes. ffmpeg's `curve=log` is not a log fade: a fade-out is still at -3.2 dB
at 97% of its length.

For 128 kbps MP3, a top roll-off before encoding was favoured on both pieces tried (clearly on combat,
slightly on a fiddle tune), one blind pair each; a small test, so listen on the piece in hand:
`ffmpeg -i in.wav -af "lowpass=f=14000:p=2,lowpass=f=14000:p=2" -c:a libmp3lame -b:a 128k out.mp3`

In a shell loop (`while read -r f; do ffmpeg ...; done`) give ffmpeg `-nostdin`: it takes the list for key presses, so names go
missing and a `q` ends a file early with exit code 0. `mw.py` does that by itself.

sox equivalents exist
(`sox in.wav -n stats`, `sox in.wav -n spectrogram`) but were not run here.

## OGG length

A loop that an engine plays as a whole file clicks when the file is a few samples longer than the music. `mw.py` keeps the length; bare ffmpeg changes it in three places (measured with 9.0.1 and 9.1, 2026-12-23):

- Copying. 9.1 writes the last packet whole, so `-c copy`, and with it every new tag, made OGGs longer: by up to 80 samples when libvorbis had made them, up to 841 when ffmpeg's own encoder had. The filter under Tagging keeps the length.
- Encoding without libvorbis, as in Homebrew's `ffmpeg`. Before 9.1 its own encoder (`-c:a vorbis -strict experimental -ac 2`) rounds the length up to a multiple of 64. It is plainer in every version (its error sat 12 dB under the signal of one synthetic loop, libvorbis q6's 33 dB), and it can abort on an OGG that it wrote itself (`Assertion failed`, `vorbisenc.c`). `ffmpeg-full` has libvorbis (keg-only, so point `MUSICWRIGHT_FFMPEG` at its `bin/ffmpeg`).
- Short files. ffmpeg puts one second into an Ogg page and misreads a file that fits into one, so `seam` finds a click that is not there. Give anything under about a second `-page_duration 200000`.

## Tagging

`mw.py gen` writes a take's provenance into FLAC, OGG and Opus takes as Vorbis comments, so a file copied out of its project still names how it was made: `MUSICWRIGHT_TAKE` (the ledger's take id), `MUSICWRIGHT_RECIPE`, `MUSICWRIGHT_MODEL`, `MUSICWRIGHT_SEED`, `COMMENT` (the caption), `LYRICS` and `ENCODED_BY`. WAV and MP3 takes are not tagged; the ledger holds their row. Idea from Plenio Music Production System (Apache-2.0), which stores its release record inside the FLAC.

```bash
# add tags without re-encoding; -map_metadata 0 keeps the existing ones (LOOPSTART/LOOPLENGTH too), the filter an OGG's length
N=$(ffprobe -v error -show_entries stream=duration_ts -of csv=p=0 in.ogg); KEEP="setts=duration=min(DURATION\,$N-PTS)"   # ffmpeg 5.1 or later
ffmpeg -y -i in.ogg -map 0 -map_metadata 0 -c copy -bsf:a "$KEEP" -metadata MUSICWRIGHT_SEED=4102 out.ogg
# change a tag an OGG already has: on the stream, since plain -metadata leaves the old value and says nothing
ffmpeg -y -i in.ogg -map 0 -map_metadata 0 -c copy -bsf:a "$KEEP" -metadata:s:a:0 LOOPSTART=96000 out.ogg
ffprobe -v error -show_entries format_tags:stream_tags -of json take.flac   # FLAC keeps tags on the format, OGG on the stream
```

Loop points do not follow the music in ffmpeg: LOOPSTART and LOOPLENGTH are copied as they are through a cut or a new rate, where they are wrong, an OGG's do not reach a FLAC, and a WAV's `smpl` chunk is dropped. `mw.py edit`, `master` and `monobass` move them (checked with ffmpeg 9.0.1, 2026-12-23).

ffmpeg folds a `DESCRIPTION` tag into `COMMENT` when writing Ogg (ffmpeg 9.0.1, 2026-11-09), so the caption goes in `COMMENT`. ffmpeg cannot write onto its own input: write a temporary file and replace.
