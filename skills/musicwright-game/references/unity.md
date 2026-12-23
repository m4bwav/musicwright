# Music in Unity (manual for Unity 6.7, read 2026-12-23)

https://docs.unity.com/en-us/engine/6000.7/manual/audio/reference/class-audio-clip, https://docs.unity.com/en-us/engine/6000.7/manual/audio/files/compatibility, Web builds: https://docs.unity.com/en-us/engine/6000.7/manual/platform-specific/webgl/develop/audio

## Import settings per music clip

| Setting | Music (long) | Short loop or stinger |
|---|---|---|
| Load Type | Streaming (decodes from disk, about 200 KB overhead per stream) | Compressed In Memory |
| Compression Format | Vorbis (quality ~70% to start; lower until audible, then raise a little) | ADPCM (3-4x smaller than PCM, cheap to decode) or PCM for stingers under about 2 s; Vorbis on a short clip wastes decode CPU (Lanham ch. 11) |
| Load In Background | on | optional |
| Preload Audio Data | no effect with Streaming | on |
| Force To Mono | off | off |
| Sample Rate Setting | Preserve | Preserve |

Avoid Decompress On Load for music (decompressed Vorbis is about 10x the memory). Unity imports
WAV, AIFF, MP3, OGG, FLAC and tracker modules; give it WAV or FLAC and let it encode Vorbis.
There is no loop import setting (loop points come from the WAV itself, below); the Preview loop
toggle is editor-only.

## Looping

- Simple loop: `AudioSource.loop = true` on a clip cut by `mw.py loop`.
- **Intro, then loop, from one WAV:** Unity reads the first loop in the file's `smpl` chunk. With Loop
  on, the clip plays from its beginning and at the loop's end goes back to the loop's start, with no
  script. `mw.py loop --intro-from` writes such a file (loops.md). Loop points in OGG tags are ignored.
  Known from Unity's Web audio page, its issue tracker and two editor tools made for this
  (R-20261223-1), not played in Unity here: listen to the jump once in a build, with the Load Type
  you ship.
- **Web builds:** Unity converts clips to AAC with the building machine's encoder, which may change the
  first 1,024 samples, so a loop that starts there clicks. Unity's own advice: a WAV source, at least
  1,024 samples before the loop, and a `smpl` loop that starts after them. `mw.py loop <take> --start 4
  --intro-from 3.95 ...` does it with 2,400 samples of the take instead of silence. There is no
  Streaming on the Web; of the two load types left, take `Decompress On Load`: a user on 6000.3 found
  that `Compressed In Memory` ignored the loop points.

## Two clips, and bar-quantised switches

For a join that a script must time, or a source that is not a WAV. Cut the two files as loops.md says.

```csharp
// two AudioSources: intro (loop off) and body (loop on)
double t = AudioSettings.dspTime + 0.2;               // schedule ~100-200 ms ahead
intro.PlayScheduled(t);
body.PlayScheduled(t + (double)intro.clip.samples / intro.clip.frequency);
```

The same scheduling switches between tracks on a bar line: compute the next bar from the
current track's start time and bpm, schedule the new source there and fade the old one.

## Mixer

Route music to an AudioMixer group. Snapshots handle states (explore, combat, paused); duck music
under dialogue or important SFX with a send to a ducking effect. Without middleware this is
enough for a card or strategy game. Set snapshot transition times from the fade rule in interactive.md: in over 0.5-1.5 s, out over 3-5 s.

- Web builds let you change a group's volume (`AudioMixer.SetFloat`) and nothing else: no effects, so no Duck Volume. Lower the music group from a script.
- Snapshots switch many values at once (states, pause, zones); an exposed parameter suits one value driven every frame from script (an intensity layer's volume).
- A level with distinct areas gets a start snapshot plus one per zone, blended by the player's distance with `AudioMixer.TransitionToSnapshots(snapshots, weights, time)`, not one global mix (Lanham ch. 4).
- A snapshot selected in the editor records every change made with no save step; check which is selected before tweaking. A script holding snapshot fields disables itself when one is unassigned rather than throwing each frame.
- Duck Volume: a send from the trigger group feeds the ducked group's receive. If the duck pumps or chatters, raise Knee before touching threshold; start attack near 10 ms (Lanham ch. 3). Duck Volume and reverb are costly: put them on a return, one reverb per mix (ch. 11).

A stinger is a plain `PlayOneShot`; use `PlayScheduled` only for a quantised one.
