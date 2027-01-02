#!/usr/bin/env python3
"""musicwright CLI: generate, measure, look at, finish and log music.

Standard-library Python 3.9+. Needs ffmpeg and ffprobe on PATH (or MUSICWRIGHT_FFMPEG
pointing at ffmpeg) for audio work; ComfyUI or the ACE-Step REST server only for `gen`.
Every command prints exactly one JSON object on stdout and fails soft with
{"ok": false, "error": ...}. Run `mw.py <command> -h` for options.

Commands
  doctor   what is installed and reachable (ffmpeg, ComfyUI hosts, music models, ACE-Step REST)
  new      scaffold a music project folder (brief.md, music.json, takes/, out/, sheets/)
  gen      render takes through ComfyUI (ACE-Step 1.5 XL, MiniMax Music 3) or the ACE-Step REST API,
           including parts added to an existing track (--task lego --src --track)
  measure  loudness (LUFS, LRA, true peak), duration, head and tail silence, clipping signs
  sheet    one PNG of spectrogram + waveform rows for several takes (the agent's way to look)
  master   bring a file to a named loudness preset: one gain where the peaks allow it, else a two-pass loudnorm that says so
  edit     trim, fade and convert one file
  join     crossfade movements into one cue
  loop     make a seamless loop (tail crossfaded into head), optionally bar-aligned, and check the seam; with --intro-from, one
           file with an intro that plays once and its loop points
  seam     score how audible a file's loop seam is, at its loop points when it has them
  duck     duck music under dialogue or a video's own sound, optionally remux the video
  mix      layer stems (gain, offset, pan) into one file and write the aligned stems
  pulse    is there a beat: onsets, inter-onset spread, autocorrelation and grid fit (stdlib)
  groove   drum microtiming: offsets of each hit from the beat in ms, per band and step of the bar; swing (stdlib)
  answer   does a layered part answer the lead: its level in the lead's rests against under its notes
  mixcheck band balance, peak-to-loudness, loudness contour, stereo and low-end mono, with flags (stdlib)
  compare  mixcheck a take beside a reference the user owns, with the differences
  preview  loudness-matched copies for fair listening (optionally blind, phone-speaker or quiet)
  monobass fold the lows under a crossover to mono and leave the rest alone
  analyze  tempo, key, tuning drift, repetition and --sections (needs librosa; prints the uv one-liner when missing)
  render   notation to audio: ABC, ASCII tab, MusicXML or MIDI -> MIDI and audio (FluidSynth or a built-in synth)
  notate   convert between ABC, MusicXML, MIDI and ASCII tab
  transcribe audio to MIDI and notation (librosa pyin for one instrument, basic-pitch for several)
  verdict  record a listener's keep/reject/maybe with notes, copied to the studio
  ledger   list a project's takes with recipes and verdicts
  slots    sound slots (slots.json) with candidate takes; a slot ships only a take a person kept
  note     append a taste note, lesson or recipe to the studio
"""
import random
import argparse
import copy
import datetime as _dt
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
import wave
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comfy_queue as cq  # noqa: E402  (same folder; stdlib only)
import notation  # noqa: E402  (same folder; stdlib only)
import promptlint  # noqa: E402  (same folder; stdlib only)

VERSION = "0.6.0"
HERE = Path(__file__).resolve().parent
REFS = HERE.parent / "references"
NODES = HERE.parent / "comfy_nodes" / "musicwright_nodes"
DEFAULT_COMFY = "http://127.0.0.1:8188,http://127.0.0.1:8000"
DEFAULT_REST = "http://127.0.0.1:8001"
AUDIO_EXT = {".wav", ".flac", ".mp3", ".ogg", ".opus", ".m4a", ".aac", ".aif", ".aiff"}


class MwError(Exception):
    pass


# ---------------------------------------------------------------- helpers

def out(obj):
    sys.stdout.write(json.dumps(obj, indent=1, ensure_ascii=False) + "\n")


def now():
    return _dt.datetime.now().isoformat(timespec="seconds")


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def studio_dir():
    return Path(os.environ.get("MUSICWRIGHT_HOME") or Path.home() / ".musicwright")


def studio_config():
    p = studio_dir() / "config.json"
    if p.exists():
        try:
            return load_json(p)
        except (OSError, ValueError):
            return {}
    return {}


def with_scheme(h):
    """'127.0.0.1:8199' -> 'http://127.0.0.1:8199'; urllib reads a bare host:port as an unknown scheme."""
    h = h.strip().rstrip("/")
    return h if "://" in h else "http://" + h


def comfy_hosts(arg=None):
    raw = arg or os.environ.get("MUSICWRIGHT_COMFYUI") or studio_config().get("comfyui") or DEFAULT_COMFY
    if isinstance(raw, list):
        raw = ",".join(raw)
    return [with_scheme(h) for h in raw.split(",") if h.strip()]


def rest_host(arg=None):
    return with_scheme(arg or os.environ.get("MUSICWRIGHT_ACESTEP") or studio_config().get("acestep_rest") or DEFAULT_REST)


def ffmpeg_bin(name="ffmpeg"):
    env = os.environ.get("MUSICWRIGHT_FFMPEG")
    if env:
        p = Path(env)
        cand = p.with_name(name + p.suffix) if name != "ffmpeg" else p
        if cand.exists():
            return str(cand)
    found = shutil.which(name)
    if not found:
        raise MwError(f"{name} not found on PATH; install ffmpeg (winget install ffmpeg, brew install ffmpeg, apt install ffmpeg) or set MUSICWRIGHT_FFMPEG")
    return found


def run(cmd, check=True):
    # No stdin for the child: ffmpeg takes what it finds there for key presses. In `while read f; do python mw.py ...` that is the list, so
    # names went missing, and a q in one of them ended a file early without an error.
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and p.returncode != 0:
        tail = "\n".join(p.stderr.strip().splitlines()[-6:])
        if "vorbisenc.c" in tail:  # an assertion that fails on some sounds; every one found was an OGG by the same encoder
            tail += ("\nThis ffmpeg has no libvorbis, and its own Vorbis encoder can abort on an OGG that it wrote itself. Start from the WAV or FLAC, "
                     "or point MUSICWRIGHT_FFMPEG at a build with libvorbis (Homebrew: ffmpeg-full)")
        raise MwError(f"{Path(cmd[0]).name} failed ({p.returncode}): {tail}")
    return p


def ffmpeg(args, check=True):
    return run([ffmpeg_bin(), "-hide_banner", "-nostats"] + args, check=check)


def probe(path):
    p = run([ffmpeg_bin("ffprobe"), "-v", "error", "-select_streams", "a:0", "-show_entries",  # a film's first stream is its picture
             "format=duration:stream=sample_rate,channels,codec_name", "-of", "json", str(path)])
    d = json.loads(p.stdout or "{}")
    st = (d.get("streams") or [{}])[0]
    return {"duration_s": round(float((d.get("format") or {}).get("duration") or 0), 3),
            "sample_rate": int(st.get("sample_rate") or 0), "channels": int(st.get("channels") or 0),
            "codec": st.get("codec_name")}


def head_of(path, seconds):
    """(length in s, peak in dBFS) of the first `seconds` of a file, counted in samples: probe() rounds to 1 ms, up to 24 samples off."""
    err = ffmpeg(["-t", f"{seconds:.6f}", "-i", str(path), "-map", "0:a:0", "-af", "astats=metadata=0:measure_perchannel=none", "-f", "null", "-"]).stderr
    n, peak = re.search(r"Number of samples: (\d+)", err), re.search(r"Peak level dB: (-?[\d.]+|-inf)", err)
    if not n or not peak:
        return 0.0, float("-inf")
    return round(int(n.group(1)) / probe(path)["sample_rate"], 6), float(peak.group(1))


def need_file(path):
    p = Path(path)
    if not p.is_file():
        raise MwError(f"no such file: {path}")
    return p


_ENCODERS = None


def has_encoder(name):
    """True when this ffmpeg build has the encoder (Homebrew's ffmpeg, for one, ships without libvorbis)."""
    global _ENCODERS
    if _ENCODERS is None:
        listing = run([ffmpeg_bin(), "-hide_banner", "-encoders"], check=False).stdout
        _ENCODERS = {ln.split()[1] for ln in listing.splitlines() if len(ln.split()) > 1 and len(ln.split()[0]) == 6}
    return name in _ENCODERS


# Ogg pages of 0.2 s, about what oggenc writes. ffmpeg's own hold 1 s, and it misreads an OGG that fits into one page: the first 128 samples
# go missing, and a copy of the file can say that it lasts for hours.
OGG_PAGES = ["-page_duration", "200000"]


def vorbis_codec():
    if has_encoder("libvorbis"):
        return ["-vn", "-c:a", "libvorbis", "-q:a", "6"] + OGG_PAGES
    # ffmpeg's built-in Vorbis encoder: experimental and plainer, but always present; exact_ogg mends the length it leaves
    return ["-vn", "-c:a", "vorbis", "-strict", "experimental", "-ac", "2"] + OGG_PAGES


def out_codec(path):
    """The encoder for a sound file. -vn where ffmpeg would add a film's picture or a cover as a video stream; the stb_vorbis decoder, for one,
    refuses such an OGG."""
    ext = Path(path).suffix.lower()
    if ext == ".ogg":
        return vorbis_codec()
    return {".wav": ["-c:a", "pcm_s24le"], ".flac": ["-c:a", "flac"],
            ".mp3": ["-c:a", "libmp3lame", "-q:a", "0"], ".opus": ["-c:a", "libopus", "-b:a", "160k"],
            ".m4a": ["-vn", "-c:a", "aac", "-b:a", "256k"]}.get(ext, [])


# ---------------------------------------------------------------- loop points

LOOP_EXT = (".wav", ".ogg", ".flac")


def frames(path):
    """Samples per channel."""
    s = json.loads(run([ffmpeg_bin("ffprobe"), "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=duration_ts,time_base,sample_rate",
                        "-of", "json", str(path)]).stdout)["streams"][0]
    num, den = (int(v) for v in s["time_base"].split("/"))
    return round(int(s.get("duration_ts") or 0) * num * int(s["sample_rate"]) / den)


def loop_points(path):
    """(first sample, one past the last) of the loop a file states: a WAV's smpl chunk, or LOOPSTART and LOOPLENGTH tags. None without one."""
    p = Path(path)
    if p.suffix.lower() == ".wav":
        with open(p, "rb") as f:
            if f.read(12)[8:] != b"WAVE":
                return None
            while True:
                h = f.read(8)
                if len(h) < 8:
                    return None
                size = struct.unpack("<I", h[4:])[0]
                if h[:4] == b"smpl" and size >= 60:
                    start, last = struct.unpack("<44x2I", f.read(52))
                    return start, last + 1
                f.seek(size + size % 2, 1)
    d = json.loads(run([ffmpeg_bin("ffprobe"), "-v", "error", "-show_entries", "format_tags:stream_tags", "-of", "json", str(p)]).stdout or "{}")
    tags = {}
    for holder in [d.get("format") or {}] + (d.get("streams") or []):
        tags.update({k.upper(): v for k, v in (holder.get("tags") or {}).items()})
    try:
        return int(tags["LOOPSTART"]), int(tags["LOOPSTART"]) + int(tags["LOOPLENGTH"])
    except (KeyError, ValueError):
        return None


def recopy(f, args, n=None):
    """Write a finished file again without encoding it: the same sound and tags, with what `args` change. A Vorbis file keeps its length, or gets
    one of `n` samples; ffmpeg 9.1 would copy its last packet whole, up to 1,023 samples too many. False, and the file as it was, when the copy
    has another length."""
    f = Path(f)
    tmp = f.with_name(f"{f.stem}.{uuid.uuid4().hex[:8]}{f.suffix}")
    cmd = ["-y", "-i", str(f), "-map", "0", "-map_metadata", "0", "-c", "copy"] + (OGG_PAGES if f.suffix.lower() in (".ogg", ".opus") else []) + args
    if f.suffix.lower() == ".ogg" and probe(f)["codec"] == "vorbis":
        n = n or frames(f)
    exact = ["-bsf:a", f"setts=duration=min(DURATION\\,{n}-PTS)"] if n else []
    try:
        if ffmpeg(cmd + exact + [str(tmp)], check=not exact).returncode:  # before ffmpeg 5.1 setts has no duration, and a copy keeps its length
            ffmpeg(cmd + [str(tmp)])
        if exact and frames(tmp) != n:
            return False
        os.replace(tmp, f)
        return True
    finally:
        tmp.unlink(missing_ok=True)


def retag(f, tags):
    """Write tags into a finished FLAC or OGG; its other tags stay, an empty value removes one."""
    args = []
    for k, v in tags.items():  # an OGG keeps its tags on the stream, a FLAC on the file
        args += ["-metadata", f"{k}={v}", "-metadata:s:a:0", f"{k}={v}"]
    if not recopy(f, args):
        raise MwError(f"ffmpeg cannot copy {Path(f).name} without changing its length, so its tags are as they were")


def exact_ogg(path, n, warn):
    """Set an OGG's length back to the `n` samples that went in. Without libvorbis, as in Homebrew's build, ffmpeg before 9.1 pads the last
    block and counts the padding, so a loop that an engine plays as a whole file clicks."""
    p = Path(path)
    if p.suffix.lower() != ".ogg" or has_encoder("libvorbis") or not 0 < frames(p) - n < 1024:
        return
    if not recopy(p, [], n):
        warn.append(f"{p.name} is {frames(p) - n} samples longer than the music, a click where an engine loops the whole file: this ffmpeg has no "
                    "libvorbis, and its own encoder pads the last block. Ship the WAV or FLAC, or point MUSICWRIGHT_FFMPEG at a build with libvorbis")


def set_loop_points(path, start, end):
    """Write loop points into a finished file: a smpl chunk in a WAV (Unity, Godot and FMOD Studio read it), else tags in samples (RPG Maker)."""
    p = Path(path)
    if p.suffix.lower() != ".wav":
        return retag(p, {"LOOPSTART": start, "LOOPLENGTH": end - start})
    rate = probe(p)["sample_rate"]
    with open(p, "r+b") as f:
        if f.seek(0, 2) % 2:
            f.write(bytes(1))
        # nine header fields (the sample period in ns, middle C, one loop), then the loop: forward, first sample, last sample played, for ever
        f.write(b"smpl" + struct.pack("<16I", 60, 0, 0, round(1e9 / rate), 60, 0, 0, 0, 1, 0, 0, 0, start, end - 1, 0, 0))
        size = f.tell() - 8
        f.seek(4)
        f.write(struct.pack("<I", size))


def point_row(start, end, rate):
    return {"start": start, "length": end - start, "start_s": round(start / rate, 6), "end_s": round(end / rate, 6)}


def keep_loop(src, dst, warn, cut=0.0):
    """Let dst, a copy of src that begins `cut` s later and may have another rate or container, loop as src does: an OGG gets its exact
    length, and the loop points of src move along. ffmpeg drops a WAV's and copies tags as they are, which is wrong after a cut or a
    new rate. Returns the points for the reply, or None."""
    if Path(dst).suffix.lower() == ".ogg" and Path(src).suffix.lower() in LOOP_EXT:
        exact_ogg(dst, round((frames(src) / probe(src)["sample_rate"] - cut) * probe(dst)["sample_rate"]), warn)
    pts = loop_points(src)
    if not pts:
        return None
    if Path(dst).suffix.lower() not in LOOP_EXT:
        warn.append(f"{Path(dst).suffix} cannot hold the loop points of {Path(src).name}; use {', '.join(LOOP_EXT)}")
        return None
    was, rate, n = probe(src)["sample_rate"], probe(dst)["sample_rate"], frames(dst)
    start = round((pts[0] / was - cut) * rate)
    end = start + round((pts[1] - pts[0]) * rate / was)
    try:
        if start < 0 or end > n + 1 or end <= start:
            warn.append(f"{Path(src).name} loops from {pts[0] / was:.3f} to {pts[1] / was:.3f} s and the result does not hold all of that, so it has no loop points")
            if loop_points(dst):
                retag(dst, {"LOOPSTART": "", "LOOPLENGTH": ""})
            return None
        set_loop_points(dst, start, min(end, n))
    except MwError as e:
        warn.append(str(e))
        return None
    return point_row(start, min(end, n), rate)


def http(url, payload=None, timeout=30):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
    return json.loads(body.decode("utf-8")) if body else {}


def http_multipart(url, fields, files, timeout=30):
    """POST form fields and files as multipart/form-data; returns the JSON reply."""
    boundary = "mw" + uuid.uuid4().hex
    body = bytearray()
    for k, v in fields.items():
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8")
    for k, path in files.items():
        p = Path(path)
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{p.name}"\r\n'
                 f'Content-Type: application/octet-stream\r\n\r\n').encode("utf-8")
        body += p.read_bytes() + b"\r\n"
    body += f"--{boundary}--\r\n".encode("utf-8")
    req = urllib.request.Request(url, data=bytes(body), headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    return json.loads(data.decode("utf-8")) if data else {}


def http_get_bytes(url, timeout=300):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read()


def out_file(path, *inputs):
    """--out as a Path with its folder created (ffmpeg does not create folders); refuses a path that is one of the inputs."""
    p = Path(path)
    if p.exists() and any(os.path.samefile(p, s) for s in inputs):
        raise MwError(f"{path} is the input file itself and would be replaced; give --out another name")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def free_name(base, used):
    """base, or base_2, base_3 ...: two inputs with one file name must not land on one output."""
    name, k = base, 1
    while name.lower() in used:
        k += 1
        name = f"{base}_{k}"
    used.add(name.lower())
    return name


def write_lf(path, text):
    """Write UTF-8 text with LF line ends (Path.write_text takes newline= only from Python 3.10)."""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def append_jsonl(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def read_jsonl(path):
    rows = []
    p = Path(path)
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    return rows


def slug(s):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_")[:60] or "take"


# ---------------------------------------------------------------- measuring

def measure_file(path, silence_db=-50.0, silence_min=0.3):
    p = need_file(path)
    info = probe(p)
    r = ffmpeg(["-i", str(p), "-af",
                f"ebur128=peak=true,silencedetect=n={silence_db}dB:d={silence_min},astats=metadata=0",
                "-f", "null", "-"])
    err = r.stderr
    res = dict(file=str(p), **info)
    summ = err[err.rfind("Summary:"):] if "Summary:" in err else ""
    m = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", summ)
    # -70 LUFS is ebur128's floor: nothing passed the absolute gate (silence, or under one 0.4 s block)
    res["lufs_i"] = float(m.group(1)) if m and m.group(1) != "-inf" and float(m.group(1)) > -70 else None
    m = re.search(r"LRA:\s+(-?[\d.]+) LU", summ)
    res["lra"] = float(m.group(1)) if m else None
    m = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS", summ, re.S)
    res["true_peak_dbtp"] = float(m.group(1)) if m and m.group(1) != "-inf" else None
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", err)]
    dur = info["duration_s"]
    head = ends[0] if starts and starts[0] <= 0.05 and ends else 0.0
    tail = 0.0
    if starts:
        last = starts[-1]
        if len(ends) < len(starts) or (ends and ends[-1] >= dur - 0.05 and ends[-1] > last):
            tail = max(0.0, dur - last)
    res["head_silence_s"] = round(head, 2)
    res["tail_silence_s"] = round(tail, 2)
    interior = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else dur
        if s > 0.05 and e < dur - 0.05:
            interior.append([round(s, 2), round(e, 2)])
    res["gaps"] = interior[:20]
    ov = err[err.rfind("Overall"):] if "Overall" in err else ""
    m = re.search(r"Peak level dB:\s+(-?[\d.]+|-inf)", ov)
    res["sample_peak_db"] = float(m.group(1)) if m and m.group(1) != "-inf" else None
    m = re.search(r"Flat factor:\s+(-?[\d.]+)", ov)
    res["flat_factor"] = float(m.group(1)) if m else None
    warn = []
    if res["sample_peak_db"] is not None and res["sample_peak_db"] > -0.1 and (res["flat_factor"] or 0) > 20:
        warn.append("clipping likely: peak at 0 dBFS with a high flat factor")
    if res["true_peak_dbtp"] is not None and res["true_peak_dbtp"] > -1.0:
        warn.append("true peak above -1 dBTP")
    if res["tail_silence_s"] > 3:
        warn.append(f"{res['tail_silence_s']} s of silence at the end (render went quiet early: trim or re-roll)")
    if res["head_silence_s"] > 1:
        warn.append(f"{res['head_silence_s']} s of silence at the start")
    if res["lufs_i"] is None:
        warn.append("no measurable loudness (silent, or shorter than 0.4 s)")
    res["warnings"] = warn
    return res


def cmd_measure(a):
    rows = [measure_file(f, a.silence_db, a.silence_min) for f in a.files]
    return {"ok": True, "files": rows}


def cmd_sheet(a):
    files = [need_file(f) for f in a.files]
    if not files:
        raise MwError("give at least one audio file")
    w, sh, wh = a.width, a.spec_height, a.wave_height
    inputs, parts, labels = [], [], []
    for i, f in enumerate(files):
        inputs += ["-i", str(f)]
        parts.append(f"[{i}:a]asplit=2[a{i}][b{i}]")
        parts.append(f"[a{i}]showspectrumpic=s={w}x{sh}:legend=0:fscale=log:stop={a.max_hz}[s{i}]")
        parts.append(f"[b{i}]showwavespic=s={w}x{wh}:split_channels=0:colors=0x9fd3ff[w{i}]")
        labels.append(f.name)
    rows = "".join(f"[s{i}][w{i}]" for i in range(len(files)))
    fc = ";".join(parts) + f";{rows}vstack=inputs={2 * len(files)}[v]"
    dst = out_file(a.out, *files)
    ffmpeg(["-y"] + inputs + ["-filter_complex", fc, "-map", "[v]", "-frames:v", "1", str(dst)])
    meas = [measure_file(f) for f in files] if a.measure else []
    return {"ok": True, "sheet": str(dst.resolve()), "rows": labels,
            "layout": f"per take, top to bottom: spectrogram {w}x{sh} (log frequency, 0-{a.max_hz} Hz, time left to right) then waveform {w}x{wh}",
            "read_it": "open the PNG and look: one bright line with harmonics = one melodic voice; broad vertical stripes = drums; a wide low band = pad, drone or bass; dark columns = silence; a dark block at the end = the render went quiet",
            "measure": meas}


# ---------------------------------------------------------------- finishing

def presets():
    return load_json(REFS / "loudness.json")["presets"]


def loudnorm_two_pass(src, dst, target_i, target_tp, target_lra, rate):
    """For a target the peaks do not allow, or a range to squeeze: anything else gets one plain gain in cmd_master."""
    r1 = ffmpeg(["-i", str(src), "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
                 "-f", "null", "-"])
    blob = r1.stderr[r1.stderr.rfind("{"):r1.stderr.rfind("}") + 1]
    try:
        m = json.loads(blob)
    except ValueError:
        raise MwError("could not read loudnorm's first-pass measurement")
    af = (f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:measured_I={m['input_i']}:"
          f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
          f"offset={m['target_offset']}:linear=true:print_format=json")
    r2 = ffmpeg(["-y", "-i", str(src), "-af", af, "-ar", str(rate)] + out_codec(dst) + [str(dst)])
    blob2 = r2.stderr[r2.stderr.rfind("{"):r2.stderr.rfind("}") + 1]
    try:
        return json.loads(blob2).get("normalization_type")
    except ValueError:
        return None


def master_peak(src, a):
    """Gain only, so the sample peak lands at --peak: a pre-master for a mastering engineer (no limiter, source rate)."""
    if a.peak > 0:
        raise MwError("--peak is a level in dBFS at or below 0, such as -6")
    before = measure_file(src)
    if before["sample_peak_db"] is None:
        raise MwError("the file is silent; nothing to normalise")
    dst = out_file(a.out, src) if a.out else src.with_name(f"{src.stem}_premaster.wav")
    g = round(a.peak - before["sample_peak_db"], 2)
    ffmpeg(["-y", "-i", str(src), "-af", f"volume={g}dB"] + out_codec(dst) + [str(dst)])
    warn = []
    loop = keep_loop(src, dst, warn)
    after = measure_file(dst)
    return {"ok": True, "out": str(dst.resolve()), "mode": "peak", "gain_db": g, **({"loop_points": loop} if loop else {}),
            "before": {k: before[k] for k in ("lufs_i", "sample_peak_db", "true_peak_dbtp")},
            "after": {k: after[k] for k in ("lufs_i", "sample_peak_db", "true_peak_dbtp", "sample_rate")},
            "warnings": warn, "next": "hand this to the mastering engineer with the reference and the destination; do not master it again here"}


def master_shared(files, a, name, ti, tp):
    """One gain for every file, so the differences between cues survive: the loudest lands on the target unless a peak would pass the ceiling."""
    if len(files) < 2:
        raise MwError("--shared-gain needs two or more files")
    before = [measure_file(f) for f in files]
    if any(m["lufs_i"] is None or m["true_peak_dbtp"] is None for m in before):
        raise MwError("a file is silent or too short to measure; --shared-gain needs a loudness and a peak from each")
    by_level = ti - max(m["lufs_i"] for m in before)
    by_peak = tp - max(m["true_peak_dbtp"] for m in before)
    g = round(min(by_level, by_peak), 2)
    od = Path(a.out) if a.out else None
    if od and od.suffix.lower() in AUDIO_EXT:
        raise MwError(f"--shared-gain writes one file per input, so --out is a folder, not {od.name}")
    if od:
        od.mkdir(parents=True, exist_ok=True)
    rows, used, warn = [], {}, []
    for f, m in zip(files, before):
        folder = od or f.parent
        dst = out_file(folder / (free_name(f"{f.stem}_shared", used.setdefault(str(folder.resolve()), set())) + ".wav"), *files)
        ffmpeg(["-y", "-i", str(f), "-af", f"volume={g}dB", "-ar", str(a.rate)] + out_codec(dst) + [str(dst)])
        loop = keep_loop(f, dst, warn)
        after = measure_file(dst)
        rows.append({"file": str(f), "out": str(dst.resolve()), "before_lufs": m["lufs_i"], "after": {k: after[k] for k in ("lufs_i", "true_peak_dbtp", "lra", "duration_s", "sample_rate")},
                     **({"loop_points": loop} if loop else {})})
    if by_peak < by_level:
        warn.append(f"the loudest file sits {round(by_level - by_peak, 1)} LU under the target because a peak would pass {tp} dBTP; no limiter is used, so limit that file first if it must reach the target")
    return {"ok": True, "mode": "shared-gain", "preset": name, "target": {"lufs": ti, "true_peak": tp}, "gain_db": g, "files": rows,
            "reading": "one gain for all, so the level differences between these files are kept; the engine or film mix still balances them against everything else",
            "warnings": warn}


def cmd_master(a):
    files = [need_file(f) for f in a.input]
    if len(files) > 1 and not a.shared_gain:
        raise MwError("master takes one file; for several, add --shared-gain")
    if a.shared_gain and a.peak is not None:
        raise MwError("--shared-gain sets its gain from loudness; it cannot be combined with --peak")
    src = files[0]
    pr = presets()
    if a.preset is not None and a.preset not in pr:
        raise MwError(f"unknown preset {a.preset}; choose from {', '.join(sorted(pr))}")
    custom = a.preset is None and (a.lufs is not None or a.tp is not None)
    name = a.preset or ("custom" if custom else "streaming")
    p = pr[a.preset or "streaming"]
    if a.peak is not None:
        return master_peak(src, a)
    ti = a.lufs if a.lufs is not None else p["lufs"]
    tp = a.tp if a.tp is not None else p["true_peak"]
    if a.shared_gain:
        return master_shared(files, a, name, ti, tp)
    before = measure_file(src)
    if before["lufs_i"] is None:
        raise MwError("nothing to master: the file is silent, or shorter than the 0.4 s a loudness measurement needs")
    dst = out_file(a.out, src) if a.out else src.with_name(f"{src.stem}_{name}.wav")
    need, room, lra = round(ti - before["lufs_i"], 2), round(tp - before["true_peak_dbtp"], 2), before["lra"] or 0.0
    warn = []
    if need <= room + 0.1 and not (a.lra is not None and a.lra < lra):
        # One plain gain. loudnorm's linear mode is the same gain, but it refuses a source whose range is over its LRA target or 0
        # and squeezes that instead, and its first pass counts the last 3 s twice (0.6 LU too loud on a 24 s cue that ends loud).
        mode, gain = "linear", min(need, room)
        ffmpeg(["-y", "-i", str(src), "-af", f"volume={gain}dB", "-ar", str(a.rate)] + out_codec(dst) + [str(dst)])
    else:
        gain, mode = None, loudnorm_two_pass(src, dst, ti, tp, 11.0 if a.lra is None else a.lra, a.rate)
        if need > room:
            warn.append(f"loudnorm changed the dynamics (dynamic mode): the target needs {need:+.1f} dB and the peaks allow {room:+.1f}. "
                        f"To keep them, lower the target by {need - room:.1f} dB.")
        else:
            warn.append(f"loudnorm squeezed the loudness range of {lra} LU towards the --lra {a.lra:g} you gave (dynamic mode); leave --lra out to keep it.")
    loop = keep_loop(src, dst, warn)
    after = measure_file(dst)
    if after["lufs_i"] is not None and abs(after["lufs_i"] - ti) > 1.0:
        warn.append(f"result {after['lufs_i']} LUFS is more than 1 LU from the target {ti}")
    return {"ok": True, "out": str(dst.resolve()), "preset": name, "target": {"lufs": ti, "true_peak": tp},
            "preset_note": None if custom else p.get("note"), "lra_hint": None if custom else p.get("lra_hint"), "normalization": mode,
            "gain_db": gain, **({"loop_points": loop} if loop else {}),
            "before": {k: before[k] for k in ("lufs_i", "true_peak_dbtp", "lra")},
            "after": {k: after[k] for k in ("lufs_i", "true_peak_dbtp", "lra", "duration_s", "sample_rate")},
            "warnings": warn}


def cmd_edit(a):
    src = need_file(a.input)
    info = probe(src)
    dur, warn = info["duration_s"] or math.inf, []  # some streams do not say how long they are
    start = a.start or 0.0
    end = a.end if a.end is not None else dur
    if math.isinf(end):
        raise MwError("the file does not say how long it is; give --end")
    if end <= start and a.end is not None:
        raise MwError("end must be after start")
    if start >= dur:
        raise MwError(f"--start {start:g} is past the end of the file ({dur:g} s)")
    if end > dur + 0.02:
        warn.append(f"the file ends at {dur:g} s, before --end {end:g}")
    whole = end >= dur  # no end in the filter then: the duration is rounded to 1 ms, and a loop must keep every sample
    end = min(end, dur)
    length = end - start
    f = [f"atrim=start={start}" + ("" if whole else f":end={end}"), "asetpts=PTS-STARTPTS"]
    lean = None
    if a.lean is not None:
        if (probe(src).get("channels") or 0) != 2:
            raise MwError("--lean needs a stereo file")
        try:
            if a.lean == "auto":
                seen = mixcheck_of(src)["stereo"] if whole and not start else None
                if seen is None:  # the part that is kept may lean another way than the whole file
                    with tempfile.TemporaryDirectory(prefix="mw_lean_") as t:
                        ffmpeg(["-y", "-i", str(src), "-af", ",".join(f), "-c:a", "pcm_f32le", str(Path(t) / "part.wav")])
                        seen = mixcheck_of(Path(t) / "part.wav")["stereo"]
                lean = seen["lean_db"]
                if abs(lean) > LEAN_DB and lean_pullers(lean, seen["lean_bands_db"]):
                    warn.append("one part leans and not the whole mix, so " + ", ".join(lean_pullers(lean, seen["lean_bands_db"]))
                                + " now lean the other way; pan that part in the stems, or re-roll")
            else:
                lean = float(a.lean)
        except ValueError:
            raise MwError("--lean takes auto, or the lean in dB as mixcheck prints it (right louder is positive)")
        if not abs(lean) <= 12:
            raise MwError(f"a lean of {lean:g} dB is no balance fault: one side is nearly or wholly empty, or it is meant that way")
        cut = 10 ** (-abs(lean) / 20)  # only the louder side is turned down, so no peak rises
        f.append(f"pan=stereo|c0={cut if lean < 0 else 1:.6f}*c0|c1={cut if lean > 0 else 1:.6f}*c1")
    for flag, v in (("--fade-in", a.fade_in), ("--fade-out", a.fade_out)):
        if v and v > length + 0.02:
            warn.append(f"{flag} {v:g} is longer than the result ({length:.2f} s), so it was shortened to that")
    if a.fade_in:
        f.append(f"afade=t=in:st=0:d={min(a.fade_in, length)}:curve=qsin")
    if a.fade_out:
        d = min(a.fade_out, length)
        f.append(f"afade=t=out:st={length - d}:d={d}:curve=qsin")
    dst = out_file(a.out, src)
    extra = ["-ar", str(a.rate)] if a.rate else []
    ffmpeg(["-y", "-i", str(src), "-af", ",".join(f)] + extra + out_codec(dst) + [str(dst)])
    loop = keep_loop(src, dst, warn, start)
    return {"ok": True, "out": str(dst.resolve()), "length_s": round(length, 3), **{k: v for k, v in probe(dst).items()},
            **({"loop_points": loop} if loop else {}), **({"lean_removed_db": lean} if lean is not None else {}), "warnings": warn}


def cmd_join(a):
    files = [need_file(f) for f in a.files]
    if len(files) < 2:
        raise MwError("join needs two or more files")
    x = a.xfade
    lengths = [float(v) for v in a.lengths.split(",")] if a.lengths else None
    if lengths and len(lengths) != len(files):
        raise MwError("--lengths needs one value per file")
    if x <= 0:
        raise MwError("--xfade must be above 0; for a hard cut give 0.01, which only hides the click")
    warn = []
    for i, f in enumerate(files):
        have = probe(f)["duration_s"]
        last = i == len(files) - 1
        want = (lengths[i] if lengths else 0.0) + (0.0 if last else x)
        if not have or have >= want - 0.02:  # 0: the file does not say how long it is
            continue
        if last:
            warn.append(f"{f.name} lasts {have:g} s, less than its --lengths {lengths[i]:g}, so the cue ends {want - have:.2f} s early")
        elif lengths:
            raise MwError(f"{f.name} lasts {have:g} s but needs {want:g} (its --lengths {lengths[i]:g} plus --xfade {x:g}), so every "
                          "hit after it would come early; render it longer, or lower its --lengths or --xfade")
        else:
            raise MwError(f"{f.name} lasts {have:g} s, less than the crossfade of {x:g} s")
    for i, f in enumerate(files):  # a generated part often writes its own ending and falls silent inside its slot
        m = measure_file(f)
        heard, handover = m["duration_s"] - m["tail_silence_s"], lengths[i] if lengths else m["duration_s"] - x
        if i < len(files) - 1 and m["tail_silence_s"] and heard < handover - 0.05:
            warn.append(f"{f.name} goes quiet at {heard:.1f} s and the next part comes in at {handover:.1f}: a hole of {handover - heard:.1f} s. "
                        "Render it 12 to 15 s longer than its slot, or pick another take")
        if i and m["head_silence_s"] > 0.5:
            warn.append(f"{f.name} starts with {m['head_silence_s']:g} s of silence, so it is heard that much after its hit; trim it (mw.py edit --start)")
    inputs, parts = [], []
    for i, f in enumerate(files):
        inputs += ["-i", str(f)]
        if lengths:
            keep = lengths[i] + (x if i < len(files) - 1 else 0)
            parts.append(f"[{i}:a]atrim=start=0:end={keep},asetpts=PTS-STARTPTS,aresample=48000[p{i}]")
        else:
            parts.append(f"[{i}:a]aresample=48000[p{i}]")
    prev = "p0"
    for i in range(1, len(files)):
        lab = f"x{i}"
        parts.append(f"[{prev}][p{i}]acrossfade=d={x}:c1=qsin:c2=qsin[{lab}]")
        prev = lab
    tail = f"[{prev}]"
    if a.fade_out:
        parts.append(f"{tail}areverse,afade=t=in:d={a.fade_out}:curve=qsin,areverse[fo]")
        tail = "[fo]"
    fc = ";".join(parts)
    dst = out_file(a.out, *files)
    ffmpeg(["-y"] + inputs + ["-filter_complex", fc, "-map", tail] + out_codec(dst) + [str(dst)])
    hits, t = [], 0.0
    if lengths:
        for L in lengths[:-1]:
            t += L
            hits.append(round(t, 3))
    return {"ok": True, "out": str(dst.resolve()), "duration_s": probe(dst)["duration_s"],
            "crossfade_starts_s": hits, "crossfade_centres_s": hits, "xfade_s": x,
            "note": f"each crossfade starts at its hit point: the next part is as loud as the last one {x / 2:g} s later and alone after {x:g} s. "
                    "For a hit that must land hard on the next part's first beat, join with --xfade 0.05. crossfade_centres_s is the old name of crossfade_starts_s",
            "warnings": warn}


def read_pcm16(path):
    """Return ([samples of each channel as array('h')], rate) from a 16-bit WAV."""
    with wave.open(str(path), "rb") as w:
        ch, rate, width, n = w.getnchannels(), w.getframerate(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if width != 2:
        raise MwError("seam check needs 16-bit PCM")
    a = array("h")
    a.frombytes(raw)
    if sys.byteorder == "big":
        a.byteswap()
    return [a[c::ch] for c in range(ch)], rate


SEAM_VERDICTS = ("clean", "check by ear", "audible seam likely")


def silent_runs(L, rate, thr):
    """(silence at the start, at the end, longest inside) in ms, where silence is every sample within +-thr."""
    n = len(L)
    head = next((i for i, v in enumerate(L) if abs(v) > thr), n)
    tail = next((i for i in range(n - head) if abs(L[n - 1 - i]) > thr), 0)
    blk, run, inner = max(1, rate // 1000), 0, 0  # inside, 1 ms blocks are close enough
    for i in range(head, n - tail, blk):
        seg = L[i:min(i + blk, n - tail)]
        run = run + 1 if max(seg) <= thr and min(seg) >= -thr else 0
        inner = max(inner, run)
    return head * 1000 / rate, tail * 1000 / rate, float(inner)


def level_change(before, after, win):
    """dB from the end of `before` to the start of `after`, a robust line through the 50 ms window levels each side, and those levels."""
    def levels(seg):
        return [20 * math.log10(max(1.0, math.sqrt(sum(v * v for v in seg[i:i + win]) / win)))
                for i in range(0, max(1, len(seg) - win + 1), win)]

    def at(db, x):
        n = len(db)
        slopes = sorted((db[j] - db[i]) / (j - i) for i in range(n) for j in range(i + 1, n)) or [0.0]
        b = slopes[len(slopes) // 2]
        a = sorted(db[i] - b * i for i in range(n))[n // 2]
        return min(max(a + b * x, min(db)), max(db))
    head, tail = levels(after), levels(before)
    return round(at(head, -0.5) - at(tail, len(tail) - 0.5), 2), head, tail


def seam_channel(L, rate):
    """One channel's loop seam: the jump against the file's own sample-to-sample motion (~1 is inaudible, >5 clicks), the
    level across the seam, and a silence at the seam that the music has nowhere else."""
    steps = sorted(abs(L[i + 1] - L[i]) for i in range(0, len(L) - 1, max(1, len(L) // 200000)))
    p99 = steps[int(len(steps) * 0.99)] or 1
    jump = abs(L[0] - L[-1])
    # 50 ms window levels over the half second each side, a robust line through each (Theil-Sen) read at the seam:
    # a hit on the first beat is one outlier, and a swell running through the seam is music, not a jump
    win = min(len(L) // 40, rate // 20) or 1
    span = min(len(L) // 4, rate // 2)
    level_jump_db, head, tail = level_change(L[-span:], L[:span], win)
    ratio = round(jump / p99, 2)
    grade = 0 if ratio <= 2 and abs(level_jump_db) < 3 else 1 if ratio <= 5 and abs(level_jump_db) < 6 else 2
    why = []
    if ratio > 2:
        why.append(f"the waveform jumps at the seam by {ratio} times the file's usual step")
    # silence = 50 dB under the music beside the seam, so a quiet passage there is not taken for one
    beside = max(sorted(head)[len(head) // 2], sorted(tail)[len(tail) // 2])
    start, end, inner = silent_runs(L, rate, max(1, int(10 ** ((beside - 50) / 20))))
    gap = start + end
    if gap >= 10 and gap > 1.5 * inner:
        grade = 2
        why.append(f"{gap:.0f} ms of silence at the seam ({end:.0f} at the end, {start:.0f} at the start) and none that long inside: encoder padding, or a cut that left a gap")
    elif abs(level_jump_db) >= 3:
        why.append(f"the level changes by {level_jump_db:+.1f} dB across the seam")
        if gap >= 10 and ratio <= 2:  # dry drums: every hit follows a rest, and so does the first one
            grade = 1
            why[-1] += f", but the file rests for {inner:.0f} ms inside too, so this may be the rest before the first hit"
    return {"seam_jump": jump, "p99_step": p99, "ratio": ratio, "level_jump_db": level_jump_db,
            "gap_ms": round(gap, 1), "verdict": SEAM_VERDICTS[grade], "why": why, "sounds": beside > 6}


def seam_score(path, bars=None):
    """The worst channel's seam (a jump on one side of a stereo loop is as audible as one on both). A channel with nothing in the
    half second either side counts only when every channel is silent there. A file with loop points is scored where its loop joins."""
    p = need_file(path)
    tmpd = None
    codec = probe(p)["codec"]
    try:
        src = p
        if p.suffix.lower() != ".wav" or codec != "pcm_s16le":
            tmpd = Path(tempfile.mkdtemp(prefix="mw_"))
            src = tmpd / "seam.wav"
            ffmpeg(["-y", "-i", str(p), "-c:a", "pcm_s16le", str(src)])
        chans, rate = read_pcm16(src)
    finally:
        if tmpd:
            shutil.rmtree(tmpd, ignore_errors=True)
    n, pts, note = len(chans[0]), loop_points(p), []
    states = frames(p) if codec == "vorbis" and p.suffix.lower() == ".ogg" else n
    if states != n:
        note.append(f"ffmpeg decoded {n} samples of a file that states {states}: it misreads a short OGG kept in one page, so this verdict is not "
                    "the file's. Check the WAV, or encode the OGG with mw.py or with -page_duration 200000")
    if pts and pts[1] <= n:
        chans = [c[pts[0]:pts[1]] for c in chans]
    elif pts:
        if states == n:
            note.append(f"its loop points end at sample {pts[1]} and it has {n}: they are from another rate or length, so the whole file was scored")
        pts = None
    if len(chans[0]) < 1000:
        raise MwError("file too short for a seam check")
    rows = [dict(seam_channel(c, rate), channel=i + 1) for i, c in enumerate(chans) if max(c) > 0 or min(c) < 0]
    if not rows:
        raise MwError(f"{p.name} is silent; there is no seam to check")
    rows = [r for r in rows if r["sounds"]] or rows
    worst = max(rows, key=lambda r: (SEAM_VERDICTS.index(r["verdict"]), r["ratio"], abs(r["level_jump_db"])))
    del worst["sounds"]
    res = {"file": str(p), **worst, "samples": len(chans[0]), "rate": rate}
    if bars:  # the same reading at every bar line inside: a composed downbeat after a held note changes level too
        L, n = chans[worst["channel"] - 1], len(chans[0])
        span, win = min(n // bars // 2, rate // 2), min(n // 40, rate // 20) or 1
        if span < 2 * win:
            raise MwError(f"{bars} bars do not fit this file: a bar would last {n / bars / rate:.2f} s")
        here = abs(level_change(L[-span:], L[:span], win)[0])
        inside = sorted(abs(level_change(L[i - span:i], L[i:i + span], win)[0]) for i in (round(n * k / bars) for k in range(1, bars)))
        res["bar_lines"] = {"seam_db": here, "inside": len(inside), "as_large_inside": sum(1 for v in inside if v >= here),
                            "median_db": inside[len(inside) // 2], "largest_db": inside[-1]}
    if pts and pts != (0, n):
        res["loop_points"] = point_row(*pts, rate)
    if codec in ("mp3", "aac"):
        note.append(f"{codec} pads both ends; ffmpeg took off what the file declares, but an engine or player that does not will play "
                    "a gap here. Ship the loop as WAV, FLAC or OGG")
    if note:
        res["note"] = "; ".join(note)
    return res


def chroma_of(samples, rate):
    """12 pitch-class energies by Goertzel over C2 to B5; stdlib, enough to compare two short windows."""
    out = [0.0] * 12
    n = len(samples)
    for midi in range(36, 84):
        w = 2 * math.pi * 440.0 * 2 ** ((midi - 69) / 12) / rate
        k = 2 * math.cos(w)
        s1 = s2 = 0.0
        for v in samples:
            s1, s2 = v + k * s1 - s2, s1
        out[midi % 12] += max(0.0, s1 * s1 + s2 * s2 - k * s1 * s2) / max(1, n)
    return out


def seam_chords(path, seconds=1.0):
    """Pitch-class match of a loop's last and first seconds. Reported, not judged: no calibrated threshold yet."""
    tmpd = Path(tempfile.mkdtemp(prefix="mw_"))
    try:
        wav = tmpd / "c.wav"
        ffmpeg(["-y", "-i", str(need_file(path)), "-ac", "1", "-ar", "8000", "-c:a", "pcm_s16le", str(wav)])
        (L,), rate = read_pcm16(wav)
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    pts, was = loop_points(path), probe(path)["sample_rate"]
    if pts and pts[1] <= frames(path):
        L = L[pts[0] * rate // was:pts[1] * rate // was]
    n = min(int(seconds * rate), len(L) // 2)
    if n < 800:
        raise MwError("file too short for a chord comparison")
    head, tail = chroma_of(L[:n], rate), chroma_of(L[-n:], rate)
    dot = sum(x * y for x, y in zip(head, tail))
    norm = math.sqrt(sum(x * x for x in head) * sum(y * y for y in tail))
    top = lambda c: [KEY_NAMES[i] for i in sorted(range(12), key=lambda i: -c[i])[:3]]
    return {"similarity": round(dot / norm, 3) if norm else None, "tail_pitches": top(tail), "head_pitches": top(head),
            "window_s": round(n / rate, 2), "note": "uncalibrated: a low value means the ends use different notes, which can still be a good chord change; judge by ear"}


def cmd_seam(a):
    if a.bars is not None and a.bars < 2:
        raise MwError("--bars takes 2 or more")
    rows = [seam_score(f, a.bars) for f in a.files]
    if a.chords:
        for r in rows:
            r["chords"] = seam_chords(r["file"])
    return {"ok": True, "files": rows}


def cmd_diff(a):
    """What changed between two aligned versions: writes b minus a (level-matched unless --raw) as audio."""
    pa, pb = need_file(a.a), need_file(a.b)
    dst = out_file(a.out, pa, pb)
    tmpd = Path(tempfile.mkdtemp(prefix="mw_diff_"))
    try:
        bufs = []
        for i, p in enumerate((pa, pb)):
            raw = tmpd / f"{i}.f32"
            ffmpeg(["-y", "-i", str(p), "-ac", "2", "-ar", str(a.rate), "-f", "f32le", "-c:a", "pcm_f32le", str(raw)])
            b = array("f")
            b.frombytes(raw.read_bytes())
            if sys.byteorder == "big":
                b.byteswap()
            bufs.append(b)
        x, y = bufs
        n = min(len(x), len(y))
        if not n:
            raise MwError("nothing to compare: a file decoded empty")
        xy = sum(x[i] * y[i] for i in range(n))
        xx = sum(x[i] * x[i] for i in range(n))
        yy = sum(y[i] * y[i] for i in range(n))
        gain = 1.0 if a.raw or not yy else xy / yy
        out = array("f", (y[i] * gain - x[i] for i in range(n)))
        rr = sum(v * v for v in out)
        res_db = round(10 * math.log10(rr / xx), 2) if rr > 0 and xx > 0 else None
        if sys.byteorder == "big":
            out.byteswap()
        rawout = tmpd / "o.f32"
        rawout.write_bytes(out.tobytes())
        codec = ["-c:a", "pcm_s24le"] if dst.suffix.lower() == ".wav" else out_codec(dst)
        ffmpeg(["-y", "-f", "f32le", "-ar", str(a.rate), "-ac", "2", "-i", str(rawout)] + codec + [str(dst)])
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    res = {"ok": True, "out": str(dst.resolve()), "residual_db": res_db, "gain_applied_db": round(20 * math.log10(abs(gain)), 2) if gain else None,
           "length_gap_s": round(abs(len(x) - len(y)) / 2 / a.rate, 3),
           "reading": "residual_db is the difference's energy against the first file; null means identical. The files must start together: an offset makes this read loud whatever changed."}
    if res["length_gap_s"] > 0.01:
        res["warning"] = "the files differ in length, so they may not be aligned; compared the shared part only"
    return res


def cmd_loop(a):
    src = need_file(a.input)
    info = probe(src)
    x = a.xfade
    start, intro = a.start or 0.0, a.intro_from
    # The tail after a plain loop is folded into its head. With an intro the first pass must stay the take itself, so the end of the
    # loop fades into what comes before its start instead, and the source needs no tail.
    fold = x if intro is None else 0.0
    if a.bars:
        if not a.bpm:
            raise MwError("--bars needs --bpm")
        if a.end is not None:
            raise MwError("give --bars or --end, not both: --bars sets the end of the loop")
        body = a.bars * a.beats_per_bar * 60.0 / a.bpm
        end = start + body + fold
    else:
        end = a.end if a.end is not None else info["duration_s"]
        body = end - start - fold
    whole = not a.bars and end >= info["duration_s"]  # to the last sample then: the stated length is rounded to 1 ms, and an MP3's holds its padding
    if end > info["duration_s"] + 1e-3:
        raise MwError(f"loop needs {end:.2f} s of source but the file is {info['duration_s']} s; lower --bars or --start")
    if body <= x:
        raise MwError("loop body must be longer than the crossfade")
    if intro is not None:
        if not 0 <= intro < start:
            raise MwError("--intro-from is where the intro begins in the take: 0 or more, and before --start, where the loop begins")
        if start < x:
            raise MwError(f"with an intro the loop's end fades into what comes before --start, so --start must be at least --xfade ({x:g} s)")
        if Path(a.out).suffix.lower() not in LOOP_EXT:
            raise MwError(f"{Path(a.out).suffix or 'a file with no ending'} cannot hold loop points; use {', '.join(LOOP_EXT)}")
    dst = out_file(a.out, src)
    is_ogg, warn = dst.suffix.lower() == ".ogg", []
    og = None if not a.ogg else dst if is_ogg else out_file(dst.with_suffix(".ogg"), src)  # take.ogg looped to take.wav --ogg would lose the take
    # out = (tail fading out + head fading in) followed by seg[x : L-x]; length L - x.
    # The crossfade is done here on raw float samples, not in an ffmpeg filter graph:
    # amix/concat graphs behave differently across ffmpeg versions (6.1 refused them).
    ch = max(1, min(info["channels"] or 2, 2))
    rate = a.rate
    tmpd = Path(tempfile.mkdtemp(prefix="mw_loop_"))
    try:
        raw_in, raw_out = tmpd / "in.f32", tmpd / "out.f32"
        t0 = start if intro is None else min(intro, start - x)
        nx, nbody, nfold = round(x * rate), round(body * rate), round(fold * rate)
        first, at = (0, 0) if intro is None else (round((intro - t0) * rate), round((start - t0) * rate))  # of the file, of the loop
        n0, need = round(t0 * rate), at + nbody + nfold
        # cut by samples after the decoder: with -ss before an M4A ffmpeg starts at its next frame, up to 1,024 samples late
        ffmpeg(["-y", "-i", str(src), "-af", f"aresample={rate},atrim=start_sample={n0}" + ("" if whole else f":end_sample={n0 + need}"),
                "-ac", str(ch), "-f", "f32le", "-c:a", "pcm_f32le", str(raw_in)])
        buf = array("f")
        buf.frombytes(raw_in.read_bytes())
        if sys.byteorder == "big":
            buf.byteswap()
        have = len(buf) // ch
        if whole:
            nbody += have - need
            body, end = nbody / rate, t0 + have / rate
            if nbody <= nx:
                raise MwError(f"only {max(0, body):.2f} s of sound is left for a loop with a crossfade of {x:g} s; lower --xfade or --start")
        elif have < need <= have + rate // 1000 + 1:  # a take cut to its bars elsewhere, rounded down: hold its last sample, where the fade-out ends
            buf.extend(buf[-ch:] * (need - have))
        elif have < need:
            raise MwError(f"decoded only {have} frames, need {need}; lower --bars, --end or --start")
        stop = at + nbody
        out_buf = array("f", buf[first * ch: stop * ch])
        # the crossfade: where it lies in the output, and in the take what fades in and what fades out
        put, fin, fout = (0, 0, stop) if intro is None else (stop - nx - first, at - nx, stop - nx)
        for i in range(nx):
            gin = math.sin(0.5 * math.pi * (i + 0.5) / nx)
            gout = math.cos(0.5 * math.pi * (i + 0.5) / nx)
            for c in range(ch):
                out_buf[(put + i) * ch + c] = buf[(fin + i) * ch + c] * gin + buf[(fout + i) * ch + c] * gout
        if sys.byteorder == "big":
            out_buf.byteswap()
        raw_out.write_bytes(out_buf.tobytes())
        # float to 16-bit gets triangular dither; 24-bit needs none (Katz)
        wav16 = ["-af", "aresample=osf=s16:dither_method=triangular", "-c:a", "pcm_s16le"]
        codec = (["-c:a", "pcm_s24le"] if a.bits == 24 else wav16) if dst.suffix.lower() == ".wav" else out_codec(dst)
        loop_tags = ["-metadata", f"LOOPSTART={at - first}", "-metadata", f"LOOPLENGTH={nbody}"]
        # an .ogg --out with --ogg or an intro is tagged in this pass; re-encoding it onto itself would fail
        meta = loop_tags if is_ogg and (a.ogg or intro is not None) else []
        render = ["-y", "-f", "f32le", "-ar", str(rate), "-ac", str(ch), "-i", str(raw_out)]
        ffmpeg(render + codec + meta + [str(dst)])
        if og and not meta:  # from the render, not from --out: that one is dithered, or may be lossy already
            ffmpeg(render + vorbis_codec() + loop_tags + [str(og)])
        if og or is_ogg:
            exact_ogg(og or dst, stop - first, warn)
        if intro is not None and not meta:
            set_loop_points(dst, at - first, stop - first)
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    res = {"ok": True, "out": str(dst.resolve()), "loop_length_s": round(body, 4), "loop_samples": nbody,
           "source_window_s": [round(t0, 3), round(end, 3)], "xfade_s": x, "seam": seam_score(dst), "warnings": warn}
    if intro is not None:
        res["loop_points"] = point_row(at - first, stop - first, rate)
        res["intro_note"] = ("the intro plays once where the engine reads the file's loop points: Unity (Loop on), Godot 4 and FMOD Studio from the WAV, "
                             "RPG Maker from the OGG; WebAudio takes them as loopStart and loopEnd. Any other player repeats the intro too, so check once in the engine")
    if dst.suffix.lower() in (".mp3", ".m4a", ".aac"):
        warn.append(f"{dst.suffix} pads both ends of the file, so a player that ignores its delay data plays a gap at the seam; use .wav, .flac or .ogg for a loop")
    if a.ogg:
        res["ogg"] = str(og.resolve())
        res["ogg_note"] = ("LOOPSTART/LOOPLENGTH (in samples) are read by RPG Maker and some players; Unity ignores them, so set Loop on the AudioSource and import "
                           + ("the WAV or this OGG" if intro is None else "the WAV, whose loop points it reads"))
    if a.bars:
        res["bars"] = a.bars
        res["bpm"] = a.bpm
    return res


VIDEO_EXT = (".mp4", ".mov", ".mkv", ".m4v", ".webm")


CARVE_HZ = 1700  # where a dip in the music frees most words (R-20270102-1 in musicwright-score)


def cmd_duck(a):
    music = need_file(a.music)
    under = need_file(a.under)
    ext = Path(a.out).suffix.lower()
    streams = json.loads(run([ffmpeg_bin("ffprobe"), "-v", "error", "-show_entries", "stream=codec_type:stream_disposition=attached_pic",
                              "-of", "json", str(under)]).stdout or "{}").get("streams", [])
    # a cover picture inside an MP3 or M4A is a video stream too, but no film
    has_video = any(s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic") for s in streams)
    if not any(s.get("codec_type") == "audio" for s in streams):
        raise MwError(f"{under.name} has no sound to duck under. To lay the music under the picture as it is: "
                      f"ffmpeg -i {under.name} -i {music.name} -map 0:v -map 1:a -c:v copy -c:a aac -shortest {Path(a.out).name}")
    remux = has_video and not a.stem and ext in VIDEO_EXT
    if has_video and not a.stem and not remux and ext not in AUDIO_EXT:
        raise MwError(f"cannot copy the picture into {ext or 'a file with no ending'}; use {', '.join(VIDEO_EXT)}, or an audio ending for the sound alone")
    g, carve = a.music_gain, a.carve
    if not 0 <= carve <= 24:
        raise MwError("--carve is how far to dip the speech band, 0 to 24 dB (9 to 15 is usual)")
    # sidechaincompress stops when either side ends and drops what the other still holds, a second or so of a FLAC. So both sides are
    # padded with silence, and a muted copy of the music ends the result at the music's last sample
    key = "[1:a]aresample=48000,apad[sc]" if a.stem else "[1:a]aresample=48000,asplit=2[sc0][keep];[sc0]apad[sc]"
    times = f"attack={a.attack}:release={a.release}"
    dip = ""
    if carve:  # the dipped music plus what the dip took out is the music again; speech shuts that second part, silence lets it back in
        q = 0.92  # 1.5 octaves
        dip = (f"[sc]asplit=2[sc][scb];[mu]asplit=2[mu1][mu2];[mu1]equalizer=f={CARVE_HZ}:t=q:w={q}:g={-carve}[dipped];"
               f"[mu2]bandpass=f={CARVE_HZ}:t=q:w={q * 10 ** (-carve / 40)},volume={1 - 10 ** (-carve / 20)}[took];"
               f"[took][scb]sidechaincompress=threshold={max(a.threshold * 0.15, 0.001)}:ratio=20:{times}[back];"
               "[dipped][back]amix=inputs=2:normalize=0[mu];")
    fc = (f"[0:a]volume={g}dB,aresample=48000,asplit=2[m0][m1];[m0]apad[mu];[m1]volume=0[len];{key};{dip}"
          f"[mu][sc]sidechaincompress=threshold={a.threshold}:ratio={a.ratio}:{times}[c];"
          "[len][c]amix=inputs=2:normalize=0:duration=first[d]")
    if not a.stem:
        fc += ";[d][keep]amix=inputs=2:normalize=0:duration=longest[o]"
    dst = out_file(a.out, music, under)
    args = ["-y", "-i", str(music), "-i", str(under), "-filter_complex", fc]
    if a.stem:
        args += ["-map", "[d]"] + out_codec(dst) + [str(dst)]
    elif remux:
        sound = ["-c:a", "libopus", "-b:a", "192k"] if ext == ".webm" else ["-c:a", "aac", "-b:a", "256k"]
        args += ["-map", "1:v", "-map", "[o]", "-c:v", "copy"] + sound + ["-shortest", str(dst)]
    else:
        args += ["-map", "[o]"] + out_codec(dst) + [str(dst)]
    ffmpeg(args)
    return {"ok": True, "out": str(dst.resolve()),
            "returns": "the ducked music alone, at the music's length" if a.stem else ("the video with the ducked mix" if remux else "the ducked music mixed with the key"),
            "duration_s": probe(dst)["duration_s"], "remuxed_video": remux,
            "settings": {"music_gain_db": g, "threshold": a.threshold, "ratio": a.ratio, "attack_ms": a.attack, "release_ms": a.release, "carve_db": carve},
            "next": "run measure on the result and master it to the destination preset"}


def per_file(spec, n, name, default=0.0):
    if not spec:
        return [default] * n
    vals = [float(v) for v in spec.split(",")]
    if len(vals) != n:
        raise MwError(f"--{name} needs one value per file ({n}), got {len(vals)}")
    return vals


def decode_f32(path, rate, tmpd, af=None):
    """Decode to interleaved stereo float32 at rate (ffmpeg decodes; the arithmetic stays in Python, L-001)."""
    raw = Path(tmpd) / (uuid.uuid4().hex + ".f32")
    ffmpeg(["-y", "-i", str(path)] + (["-af", af] if af else []) + ["-ac", "2", "-ar", str(rate), "-f", "f32le", "-c:a", "pcm_f32le", str(raw)])
    buf = array("f")
    buf.frombytes(raw.read_bytes())
    if sys.byteorder == "big":
        buf.byteswap()
    raw.unlink()
    return buf


def encode_f32(buf, rate, dst, tmpd):
    raw = Path(tmpd) / (uuid.uuid4().hex + ".f32")
    b = array("f", buf)
    if sys.byteorder == "big":
        b.byteswap()
    raw.write_bytes(b.tobytes())
    ffmpeg(["-y", "-f", "f32le", "-ar", str(rate), "-ac", "2", "-i", str(raw)] + out_codec(dst) + [str(dst)])
    raw.unlink()


def automation(specs, n, flag="--automate", unit="DB", eg="2:0=0,28=0,30=-3"):
    """--automate '2:0=0,28=0,30=-3' (repeatable): file number, then seconds=value breakpoints on the mix timeline.
    --pan-keys uses the same form with pan positions (-1..1) as values."""
    env = [None] * n
    for spec in specs or []:
        idx, _, pts = spec.partition(":")
        try:
            k = int(idx) - 1
            pairs = sorted((float(t), float(g)) for t, g in (p.split("=") for p in pts.split(",")))
        except ValueError:
            raise MwError(f"{flag} takes FILE:SECONDS={unit},SECONDS={unit}, e.g. {eg}; got {spec}")
        if not 0 <= k < n or not pairs:
            raise MwError(f"{flag} {spec}: file number must be 1 to {n}, with at least one breakpoint")
        env[k] = pairs
    return env


def pan_gains(pan, lin=1.0):
    """Equal-power balance: centre leaves both channels at unity, hard left or right is +3 dB on one side."""
    ang = (pan + 1) * math.pi / 4
    return lin * math.cos(ang) * math.sqrt(2), lin * math.sin(ang) * math.sqrt(2)


def gain_at(pairs, t):
    """dB at time t: held before the first and after the last breakpoint, linear in dB between them."""
    if t <= pairs[0][0]:
        return pairs[0][1]
    for (t0, g0), (t1, g1) in zip(pairs, pairs[1:]):
        if t <= t1:
            return g0 + (g1 - g0) * (t - t0) / (t1 - t0) if t1 > t0 else g1
    return pairs[-1][1]


def cmd_mix(a):
    files = [need_file(f) for f in a.files]
    n = len(files)
    gains = per_file(a.gains, n, "gains")
    offsets = per_file(a.offsets, n, "offsets")
    pans = per_file(a.pans, n, "pans")
    shelves = per_file(a.shelves, n, "shelves")
    envs = automation(a.automate, n)
    pkeys = automation(a.pan_keys, n, "--pan-keys", "PAN", "1:0=-1,8=1")
    if any(abs(p) > 1 for p in pans) or any(abs(v) > 1 for k in pkeys if k for _, v in k):
        raise MwError("--pans and --pan-keys values run from -1 (left) to 1 (right)")
    dst = out_file(a.out, *files)
    rate = a.rate
    tmpd = Path(tempfile.mkdtemp(prefix="mw_mix_"))
    try:
        stems = []
        for f, g, off, pan, sh in zip(files, gains, offsets, pans, shelves):
            buf = decode_f32(f, rate, tmpd, f"highshelf=g={sh}:f={a.shelf_hz}" if sh else None)
            lin = 10 ** (g / 20.0)
            gl, gr = pan_gains(pan, lin)
            shift = int(round(off * rate))
            if shift < 0:
                buf = buf[-shift * 2:]
            stems.append((buf, max(shift, 0), gl, gr))
        ends = [s[1] + len(s[0]) // 2 for s in stems]
        if a.length == "longest":
            total = max(ends)
        elif a.length == "first":
            total = ends[0]
        else:
            total = int(round(float(a.length) * rate))
        if total <= 0:
            raise MwError("the mix would be empty; check --offsets and --length")
        mix = array("f", bytes(4 * 2 * total))
        aligned = []
        blk = rate // 100  # automation resolution: 10 ms
        for (buf, start, gl, gr), env, pk, g in zip(stems, envs, pkeys, gains):
            one = array("f", bytes(4 * 2 * total)) if a.stems else None
            frames = min(len(buf) // 2, total - start)
            mult = [10 ** (gain_at(env, b / 100.0) / 20.0) for b in range(total // blk + 2)] if env else None
            # moving pan: linear between keys, equal power, one pair of channel gains per 10 ms block
            lr = [pan_gains(gain_at(pk, b / 100.0), 10 ** (g / 20.0)) for b in range(total // blk + 2)] if pk else None
            for i in range(max(frames, 0)):
                j, k = 2 * (start + i), 2 * i
                if lr:
                    gl, gr = lr[(start + i) // blk]
                left, right = buf[k] * gl, buf[k + 1] * gr
                if mult:
                    m = mult[(start + i) // blk]
                    left, right = left * m, right * m
                mix[j] += left
                mix[j + 1] += right
                if one is not None:
                    one[j], one[j + 1] = left, right
            aligned.append(one)
        peak = max(max(mix), -min(mix))
        warn, scale = [], 1.0
        ceiling = 10 ** (-1 / 20.0)
        if peak > ceiling and not a.no_limit:
            scale = ceiling / peak
            mix = array("f", (v * scale for v in mix))
            warn.append(f"the sum peaked at {20 * math.log10(peak):+.1f} dBFS; mix and stems scaled by {20 * math.log10(scale):.1f} dB to peak at -1 dBFS (master it afterwards)")
        encode_f32(mix, rate, dst, tmpd)
        stem_files = []
        if a.stems:
            sd = Path(a.stems)
            for i, (f, one) in enumerate(zip(files, aligned), 1):
                if scale != 1.0:
                    one = array("f", (v * scale for v in one))
                sf = out_file(sd / f"{i:02d}_{slug(f.stem)}.wav", *files)
                encode_f32(one, rate, sf, tmpd)
                stem_files.append(str(sf.resolve()))
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    m = measure_file(dst)
    return {"ok": True, "out": str(dst.resolve()), "duration_s": round(total / rate, 3),
            "layers": [{"file": str(f), "gain_db": g, "offset_s": o, "pan": p, "high_shelf_db": sh, "automation": e, "pan_keys": pk}
                       for f, g, o, p, sh, e, pk in zip(files, gains, offsets, pans, shelves, envs, pkeys)],
            "scaled_db": round(20 * math.log10(scale), 2), "stems": stem_files,
            "measure": {k: m[k] for k in ("lufs_i", "true_peak_dbtp", "lra")}, "warnings": warn,
            "next": "sheet the mix beside its stems, then master it to the destination preset"}


ANALYZE_READING = ("pointers for what to listen to, not verdicts. tuning cents are against A440, one value per 10 s window; "
                   "spread_cents is the 10th-90th percentile range (bends, vibrato and pitch effects raise it), trend_cents the "
                   "last third against the first; repetition.share is the part of the track that repeats an 8 s block heard "
                   "earlier (reported, not flagged: a listener heard a bed at 0.98 as less stuck than one at 0.13); harmony says how often the chords move (changes_per_min, longest_span_s, top2_share), uncalibrated and not flagged: a low rate names a one-chord take but suits an ambient bed, and it does not say which chords; sections come from timbre and harmony changes (4/4 assumed for bars); tempo can be doubled or halved, may be wrong on one file in ten or more even past that, and means little on rubato")


def harmony_of(y, sr, np, librosa):
    """How often the harmony moves: 24 triads, log chroma, a sticky Viterbi. Labels are too unreliable to print (Mueller 5.3, 5.4)."""
    hop = 2048
    if len(y) < 4 * hop:
        return None
    tune = float(librosa.estimate_tuning(y=y, sr=sr))
    c = librosa.feature.chroma_stft(y=y, sr=sr, hop_length=hop, tuning=tune, norm=None)
    energy = c.sum(axis=0)
    voiced = energy > energy.max() * 1e-3 if energy.max() > 0 else np.zeros(c.shape[1], dtype=bool)
    if voiced.sum() < 8:
        return None
    c = np.log1p(100 * c[:, voiced] / energy.max())  # scale first, or compression flattens every bin
    c = c / (np.linalg.norm(c, axis=0) + 1e-9)
    t = np.zeros((12, 24))
    for r in range(12):
        t[[r, (r + 4) % 12, (r + 7) % 12], r] = 1  # major
        t[[r, (r + 3) % 12, (r + 7) % 12], r + 12] = 1  # minor
    t = t / np.linalg.norm(t, axis=0)
    prob = np.maximum(t.T @ c, 1e-3)
    prob = prob / prob.sum(axis=0, keepdims=True)
    stay = 0.9
    trans = np.full((24, 24), (1 - stay) / 23)
    np.fill_diagonal(trans, stay)
    path = librosa.sequence.viterbi(prob, trans)
    per_s = sr / hop
    minutes = len(path) / per_s / 60
    moves = np.flatnonzero(np.diff(path))
    edges = np.concatenate(([0], moves + 1, [len(path)]))
    counts = np.bincount(path, minlength=24)
    return {"changes_per_min": round(float(len(moves) / minutes), 1),
            "longest_span_s": round(float(np.diff(edges).max() / per_s), 1),
            "top2_share": round(float(np.sort(counts)[-2:].sum() / len(path)), 2)}


def tuning_of(y, sr, np, librosa):
    n = 10 * sr
    gate = 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-12) - 20  # skip windows 20 dB under the file
    c = np.array([float(librosa.estimate_tuning(y=y[i:i + n], sr=sr)) * 100 for i in range(0, max(1, len(y) - n // 2), n)
                  if 20 * np.log10(np.sqrt(np.mean(y[i:i + n] ** 2)) + 1e-12) >= gate])
    if not len(c):
        return None
    centre = float(np.angle(np.mean(np.exp(2j * np.pi * c / 100)))) * 100 / (2 * np.pi)  # circular: +49 and -49 are 2 cents apart
    dev = (c - centre + 50) % 100 - 50
    k = len(dev) // 3
    return {"cents": round(centre, 1), "spread_cents": round(float(np.percentile(dev, 90) - np.percentile(dev, 10)), 1),
            "trend_cents": round(float(np.median(dev[-k:]) - np.median(dev[:k])), 1) if len(dev) >= 9 else None,
            "windows": int(len(dev))}


def structure_of(y, sr, np, librosa, sections):
    hop = max(0.5, len(y) / sr / 2400)  # at most 2400 frames, so a long reference stays in memory
    k = max(1, int(hop * sr / 512))
    ch = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=512)
    mf = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, hop_length=512)[1:]
    m = min(ch.shape[1], mf.shape[1]) // k
    ch, mf = (x[:, :m * k].reshape(x.shape[0], m, k).mean(axis=2) for x in (ch, mf))
    mf = (mf - mf.mean(axis=1, keepdims=True)) / (mf.std(axis=1, keepdims=True) + 1e-9)
    ch, mf = (x / (np.linalg.norm(x, axis=0, keepdims=True) + 1e-9) for x in (ch, mf))
    S = (0.5 * (ch.T @ ch) + 0.5 * (mf.T @ mf)).astype(np.float32)
    hop = k * 512 / sr
    b, cover, best = max(2, int(8 / hop)), np.zeros(m + 1), (0, 0)
    for lag in range(b, m - b):  # an 8 s block that matches the one `lag` earlier (mean similarity 0.9 or more)
        hits = np.nonzero(np.convolve(np.diagonal(S, offset=lag), np.ones(b) / b, mode="valid") >= 0.9)[0]
        if len(hits):
            np.add.at(cover, hits + lag, 1)
            np.add.at(cover, np.minimum(hits + lag + b, m), -1)
            best = max(best, (len(hits), lag))
    rep = {"share": round(float((np.cumsum(cover)[:m] > 0).mean()), 2) if m else 0.0,
           "block_period_s": round(best[1] * hop, 1) if best[0] else None}
    if sections is None:
        return rep, None
    w = max(2, int(12 / hop))  # Foote novelty: a checkerboard kernel 24 s wide along the diagonal
    g = np.outer(np.hanning(2 * w), np.hanning(2 * w))
    K = g * np.kron([[1, -1], [-1, 1]], np.ones((w, w))) / g.sum()
    Sp = np.pad(S, w, mode="edge")
    nov = np.array([float(np.sum(Sp[i:i + 2 * w, i:i + 2 * w] * K)) for i in range(m)])
    count = sections
    if not count:  # the number of sections comes from novelty peaks over 0.12, 12 s apart
        md, peaks = max(1, int(12 / hop)), []
        for i in np.argsort(-nov):
            if nov[i] < 0.12:
                break
            if md // 2 <= i <= m - md // 2 and all(abs(i - p) >= md for p in peaks):
                peaks.append(i)
        count = len(peaks) + 1
    F = np.array([np.convolve(r, np.ones(8) / 8, mode="same") for r in np.vstack([ch, mf])])
    starts = [int(i) for i in librosa.segment.agglomerative(F, min(count, m))] if count > 1 else [0]
    return rep, [round(i * hop, 1) for i in starts] + [round(len(y) / sr, 1)]


KEY_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def key_relation(a, b):
    """How key b relates to key a ("A minor", "C major"): relative, parallel, fifth, or None."""
    (ta, ma), (tb, mb) = [(KEY_NAMES.index(k.split()[0]), k.split()[1]) for k in (a, b)]
    d = (tb - ta) % 12
    if ma != mb:
        if ta == tb:
            return "parallel"
        if (ma == "major" and d == 9) or (ma == "minor" and d == 3):
            return "relative"
        return None
    return "fifth" if d in (5, 7) else None


def cmd_analyze(a):
    try:
        import librosa  # noqa: F401
        import numpy as np
    except ImportError:
        script = Path(__file__).resolve()
        return {"ok": False, "error": "librosa is not installed in this Python",
                "fix": f'uv run --no-project --python 3.12 --with librosa --with soundfile python "{script}" analyze ' + " ".join(f'"{f}"' for f in a.files)}
    import librosa
    import numpy as np
    tags = None
    if a.sections is not None and not str(a.sections).strip().isdigit():
        tags = [t.strip() for t in str(a.sections).split("|") if t.strip()]
    want = None if a.sections is None else (len(tags) if tags is not None else int(a.sections))
    maj = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
    mnr = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
    names = KEY_NAMES
    rows = []
    for f in a.files:
        y, sr = librosa.load(str(need_file(f)), sr=None, mono=True)
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr, start_bpm=a.bpm) if a.bpm else librosa.beat.beat_track(y=y, sr=sr)
        beat_s = librosa.frames_to_time(beats, sr=sr)
        chroma = librosa.feature.chroma_cqt(y=y, sr=sr).mean(axis=1)
        cands = sorted(((float(np.corrcoef(np.roll(p, k), chroma)[0, 1]), names[k] + (" major" if mj else " minor"))
                        for mj, p in ((1, maj), (0, mnr)) for k in range(12)), reverse=True)

        def key_in(seg):
            c = librosa.feature.chroma_cqt(y=seg, sr=sr).mean(axis=1)
            return max(((float(np.corrcoef(np.roll(p, k), c)[0, 1]), names[k] + (" major" if mj else " minor"))
                        for mj, p in ((1, maj), (0, mnr)) for k in range(12)))[1]
        part = int(min(15.0, len(y) / sr / 3) * sr)
        key_ends = {"head": key_in(y[:part]), "tail": key_in(y[-part:])} if part >= sr * 3 else None
        onset = librosa.onset.onset_strength(y=y, sr=sr)
        bpm = float(np.atleast_1d(tempo)[0])
        y = librosa.resample(y, orig_sr=sr, target_sr=22050) if sr != 22050 else y  # the rate the new measures were calibrated at
        sr = 22050
        row = {"file": str(f), "tempo_bpm": round(bpm, 2), "beats": int(len(beats)),
               "key": cands[0][1], "key_confidence": round(cands[0][0], 2), "runner_up": cands[1][1],
               "key_margin": round(cands[0][0] - cands[1][0], 3), "runner_up_relation": key_relation(cands[0][1], cands[1][1]),
               "onset_strength_mean": round(float(onset.mean()), 3),
               "note": "tempo can come back doubled or halved; key estimates on modal or pentatonic music often name the relative major/minor"}
        if a.bpm:
            row["tempo_prior_bpm"] = a.bpm
        if key_ends:
            row["key_ends"] = dict(key_ends, agree_with_whole=[k for k in ("head", "tail") if key_ends[k] == row["key"]])
        row["tuning"] = tuning_of(y, sr, np, librosa)
        row["harmony"] = harmony_of(y, sr, np, librosa)
        row["repetition"], cuts = structure_of(y, sr, np, librosa, want)
        if cuts is not None:
            if len(beat_s):  # move each inner boundary to the nearest beat
                cuts = [cuts[0]] + [round(float(beat_s[np.argmin(np.abs(beat_s - c))]), 1) for c in cuts[1:-1]] + [cuts[-1]]
            bar = 240 / bpm if bpm > 0 else None
            row["sections"] = [{"name": tags[i] if tags and i < len(tags) else None, "start_s": s, "end_s": e,
                                "start_bar": int(round(s / bar)) + 1 if bar else None,
                                "bars": round((e - s) / bar, 1) if bar else None} for i, (s, e) in enumerate(zip(cuts, cuts[1:]))]
            row["sections_found"] = len(row["sections"])
        flags = []
        t = row["tuning"] or {}
        if t and abs(t["cents"]) >= 15:
            flags.append({"code": "OFF-A440", "says": f"tuned {t['cents']:+} cents from A440: a part rendered or played at A440 will beat against it",
                          "try": "fine on its own; before layering, pick a take that agrees or pitch-shift the layer by the same cents"})
        if t.get("trend_cents") is not None and abs(t["trend_cents"]) >= 15:
            flags.append({"code": "DRIFT", "says": f"pitch moves {t['trend_cents']:+} cents from the first third to the last",
                          "try": "listen for a slow sag or rise; re-roll, or layer nothing sustained over it"})
        if row["key_margin"] < 0.05:  # Krumhansl profiles score near keys close together (Lerch sec. 7.5.2)
            flags.append({"code": "KEY-AMBIGUOUS", "says": f"{row['key']} only just beats {row['runner_up']} ({row['runner_up_relation'] or 'unrelated'})",
                          "try": "name both keys in the caption or brief, or check the bass note of the first and last chord by ear"})
        row["flags"] = flags
        rows.append(row)
    base = (rows[0].get("tuning") or {}).get("cents") if rows else None
    for r in rows[1:]:
        c = (r.get("tuning") or {}).get("cents")
        if base is not None and c is not None:
            r["cents_from_first"] = gap = round((c - base + 50) % 100 - 50, 1)
            if abs(gap) > 30:  # a listener heard two flutes 28 cents apart as in tune (2026-10-23)
                r["flags"].append({"code": "TUNING-GAP", "says": f"{gap:+} cents from {Path(rows[0]['file']).name}: held notes together will beat",
                                   "try": "pick takes that agree, or pitch-shift one by the gap before mixing"})
    return {"ok": True, "librosa": librosa.__version__, "files": rows, "reading": ANALYZE_READING}


# ---------------------------------------------------------------- pulse and answer (stdlib measures)

ENV_RATE, ENV_HOP = 8000, 0.01  # 8 kHz mono, 10 ms frames


def envelope_db(path, tmpd):
    """Frame levels in dB (20 ms windows every 10 ms) of a file decoded to 8 kHz mono."""
    raw = Path(tmpd) / (uuid.uuid4().hex + ".f32")
    ffmpeg(["-y", "-i", str(path), "-ac", "1", "-ar", str(ENV_RATE), "-f", "f32le", "-c:a", "pcm_f32le", str(raw)])
    buf = array("f")
    buf.frombytes(raw.read_bytes())
    if sys.byteorder == "big":
        buf.byteswap()
    raw.unlink()
    hop, win = int(ENV_RATE * ENV_HOP), int(ENV_RATE * 0.02)
    env = []
    for i in range(0, max(len(buf) - win, 0) + 1, hop):
        s = sum(v * v for v in buf[i:i + win]) / win
        env.append(10 * math.log10(s) if s > 1e-12 else -120.0)
    return env


def local_threshold(sm, half=150, step=10, k=1.5):
    """Per-frame threshold: the median of the novelty within +-half frames plus k spreads of that window.

    A global threshold misses the hits of a quiet intro once a loud section raises it (Lerch, Audio Content
    Analysis, 2nd ed., sec. 9.3.2); the spread is the window's mean absolute deviation, floored so silence stays quiet."""
    thr, n = [0.0] * len(sm), len(sm)
    for c in range(0, n, step):
        w = sorted(sm[max(0, c - half):c + half + 1])
        med = w[len(w) // 2]
        dev = max(sum(abs(v - med) for v in w) / len(w), 0.05)
        for i in range(c, min(c + step, n)):
            thr[i] = med + k * 2 * dev
    return thr


def onsets_from_env(env, floor_db=-50.0, threshold="global"):
    """Onset frames: peaks of the rising level (dB per 10 ms) above a global or a moving-median threshold."""
    flux = [0.0] + [max(0.0, env[i] - env[i - 1]) if env[i] > floor_db else 0.0 for i in range(1, len(env))]
    sm = [sum(flux[max(0, i - 1):i + 2]) / 3 for i in range(len(flux))]
    mean = sum(sm) / max(len(sm), 1)
    sd = math.sqrt(sum((v - mean) ** 2 for v in sm) / max(len(sm), 1))
    thr = local_threshold(sm) if threshold == "adaptive" else [mean + 1.5 * sd] * len(sm)
    gap, last, hits = int(0.08 / ENV_HOP), -10 ** 9, []
    for i in range(1, len(sm) - 1):
        if sm[i] > thr[i] and sm[i] >= sm[i - 1] and sm[i] >= sm[i + 1] and i - last >= gap:
            hits.append(i)
            last = i
    return sm, hits


def grid_deviation(times, period):
    """Mean distance of onsets from the best-phased grid (the beat, or its halves or thirds), in grid steps.

    0 is on the grid; random onsets score grid_chance, computed the same way."""
    best = 1.0
    for div in (1, 2, 3):
        step = period / div
        for k in range(40):
            ph = period * k / 40
            d = sum(abs(((t - ph) / step + 0.5) % 1 - 0.5) for t in times) / len(times)
            best = min(best, d)
    return best


def pulse_of(path, tmpd, threshold="global"):
    import random
    env = envelope_db(path, tmpd)
    strength, hits = onsets_from_env(env, threshold=threshold)
    times = [h * ENV_HOP for h in hits]
    dur = len(env) * ENV_HOP
    row = {"file": str(path), "duration_s": round(dur, 2), "threshold": threshold, "onsets": len(times),
           "onsets_per_min": round(60 * len(times) / dur, 1) if dur else 0}
    if len(times) < 6:
        row.update({"pulse": "none", "why": "fewer than 6 onsets"})
        return row
    rise = sorted(max(env[h:h + 4]) - min(env[max(0, h - 6):h + 1]) for h in hits)
    row["onset_rise_db"] = round(rise[len(rise) // 2], 2)  # median level rise over an onset; a hit rises several dB
    iois = [b - a for a, b in zip(times, times[1:])]
    m = sum(iois) / len(iois)
    row["ioi_cv"] = round(math.sqrt(sum((v - m) ** 2 for v in iois) / len(iois)) / m, 2)
    mu = sum(strength) / len(strength)
    x = [v - mu for v in strength]
    e0 = sum(v * v for v in x) or 1.0
    lags = range(int(0.25 / ENV_HOP), min(int(2.0 / ENV_HOP), len(x) // 2) + 1)  # 240 to 30 bpm
    ac = [(L, sum(x[i] * x[i + L] for i in range(len(x) - L)) / e0) for L in lags]
    vals = sorted(v for _, v in ac)
    med = vals[len(vals) // 2]
    lag, peak = max(ac, key=lambda t: t[1])
    period = lag * ENV_HOP
    bpm = 60 / period
    while bpm < 60:
        bpm *= 2
    while bpm > 180:
        bpm /= 2
    dev = grid_deviation(times, period)
    rng = random.Random(1)
    chance = sum(grid_deviation(sorted(rng.uniform(0, dur) for _ in times), period) for _ in range(20)) / 20
    contrast = peak - med
    votes = (contrast >= 0.2) * 2 + (contrast >= 0.15) + (dev <= 0.75 * chance) + (row["ioi_cv"] <= 0.5)
    row.update({"autocorr_peak": round(peak, 2), "autocorr_median": round(med, 2), "autocorr_contrast": round(contrast, 2),
                "tempo_bpm": round(bpm, 1), "grid_deviation": round(dev, 3), "grid_chance": round(chance, 3),
                "pulse": "steady" if votes >= 3 else ("weak" if votes >= 1 else "none")})
    if row["onset_rise_db"] < 1.0:  # real renders measured 2.4 dB or more; a swelling tone's ripple 0.4
        row.update({"pulse": "none", "why": "onsets rise under 1 dB: a swell or level ripple, not hits"})
    if row["pulse"] == "none":  # no beat, so no tempo or grid to report
        row.update({"tempo_bpm": None, "grid_deviation": None, "grid_chance": None})
    return row


def cmd_fatigue(a):
    L = [float(x) for x in a.tracks]
    g = sorted(float(x) for x in (a.gap + "," + a.gap).split(",")[:2])
    if min(L) <= 0 or a.session <= 0 or g[0] < 0:
        raise MwError("track lengths and --session must be positive, --gap MIN,MAX not negative")
    rng, heard, music = random.Random(a.seed), [0.0] * len(L), 0.0
    for _ in range(a.runs):
        t, i = 0.0, 0
        while t < a.session:
            p = min(L[i % len(L)], a.session - t)
            heard[i % len(L)] += p / a.runs
            music += p / a.runs
            t += p + rng.uniform(*g)
            i += 1
    h = a.session / 3600
    per = [round(x / n, 2) for x, n in zip(heard, L)]
    return {"ok": True, "gap_s": g, "music_fraction": round(music / a.session, 3), "plays_per_hour": round(sum(per) / h, 1),
            "plays_per_track": per, "reading": "a song cut off at the session end counts by the share heard"}


def cmd_pulse(a):
    tmpd = Path(tempfile.mkdtemp(prefix="mw_pulse_"))
    try:
        rows = [pulse_of(need_file(f), tmpd, a.threshold) for f in a.files]
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    return {"ok": True, "files": rows,
            "reading": "steady: a beat a percussion part can lock to (tempo_bpm may be doubled or halved); "
                       "weak or none: free time, so place accents on phrases or re-render on a fixed tempo rather than adding a beat. "
                       "a track that builds from a quiet intro: rerun with --threshold adaptive, the global one misses the quiet hits. grid_deviation near grid_chance means the onsets ignore the grid; ioi_cv above about 0.8 is rubato or phrase-led; onset_rise_db under 1 means no hits at all; vibrato and tremolo can make false onsets"}


GROOVE_RATE = 22050
GROOVE_BANDS = {"low": "lowpass=f=150,lowpass=f=150", "mid": "highpass=f=250,highpass=f=250,lowpass=f=5000",
                "high": "highpass=f=7000,highpass=f=7000"}  # kick, snare, hats


def cmd_groove(a):
    """Drum microtiming: each hit's offset from a beat grid fitted to one band, per step of the bar (groove.py)."""
    import groove
    p = need_file(a.file)
    names = ["all"] if a.no_bands else list(GROOVE_BANDS) + ["all"]  # "all" times the bands (groove.align)
    anchor = "all" if a.no_bands else a.anchor
    if anchor not in names or (anchor == "all" and not a.no_bands):
        raise MwError("--anchor must be low, mid or high (or use --no-bands)")
    tmpd = Path(tempfile.mkdtemp(prefix="mw_groove_"))
    try:
        bands = {}
        for n in names:
            raw = tmpd / f"{n}.f32"
            # causal filters: zero-phase ringing read kicks about 11 ms early; the ~1 ms delay groove.align takes off
            af = [] if n == "all" else ["-af", GROOVE_BANDS[n]]
            ffmpeg(["-y", "-i", str(p), "-ac", "1"] + af + ["-ar", str(GROOVE_RATE), "-f", "f32le", "-c:a", "pcm_f32le", str(raw)])
            b = array("f")
            b.frombytes(raw.read_bytes())
            if sys.byteorder == "big":
                b.byteswap()
            bands[n] = b
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    if not any(len(b) for b in bands.values()):
        raise MwError("the file decoded empty")
    try:
        d = groove.measure(bands, GROOVE_RATE, a.bpm, a.steps, a.beats, anchor, a.first_beat, a.max_share)
    except ValueError as e:
        return {"ok": False, "command": "groove", "file": str(p), "error": str(e)}
    warnings = []
    if abs(d["bpm_fitted"] - a.bpm) > 0.02 * a.bpm:
        warnings.append(f"the {d['anchor']} hits fit {d['bpm_fitted']} bpm, more than 2% from --bpm; check the tempo")
    if d["anchor"] != anchor:
        warnings.append(f"too few {anchor} hits near a beat; the grid was fitted to the {d['anchor']} band instead")
    return dict({"ok": True, "command": "groove", "file": str(p)}, **d, warnings=warnings, reading=(
        "offsets in ms against a grid fitted to the anchor band's hits (negative = early); the anchor sits near 0 by "
        "construction, so read the other bands against it. Steps count from the beat nearest the first kick (--first-beat "
        "moves it). Each attack adds about 1 ms: compare hits of one kit, not numbers across records. Bands overlap: a loud "
        "snare can leak into high. swing_pct: where the off note of each pair sits, 50 straight, 66.7 triplet."))


def _decode_f32(path, rate, tmpd, tag):
    raw = tmpd / f"{tag}.f32"
    ffmpeg(["-y", "-i", str(path), "-ac", "1", "-ar", str(rate), "-f", "f32le", "-c:a", "pcm_f32le", str(raw)])
    b = array("f")
    b.frombytes(raw.read_bytes())
    if sys.byteorder == "big":
        b.byteswap()
    return b


def cmd_envelopes(a):
    """Per-frame band energies, 200 ms loudness, onsets, beats and chroma for driving visuals."""
    import envelopes as env
    p = need_file(a.file)
    if a.fps <= 0 or a.fps > 240:
        raise MwError("--fps must be between 1 and 240")
    warnings = []
    codec = (probe(p).get("codec") or "").lower()
    if p.suffix.lower() == ".mp3" or codec == "mp3":
        if not a.allow_mp3:
            return {"ok": False, "command": "envelopes", "error": "refusing to measure an MP3: its encoder delay shifts every time and its lowpass empties the top bands",
                    "fix": "measure the WAV or FLAC master, or pass --allow-mp3 to measure it anyway"}
        warnings.append("measured an MP3: times run late by the encoder delay (about 25 ms) and bands above about 16 kHz are empty")
    tmpd = Path(tempfile.mkdtemp(prefix="mw_env_"))
    try:
        main = _decode_f32(p, a.rate, tmpd, "m")
        low = _decode_f32(p, a.rate // 4, tmpd, "l")
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    if not len(main):
        raise MwError("the file decoded empty")
    d = env.compute(main, a.rate, low, a.rate // 4, a.fps, a.bands)
    d["source"] = str(p.resolve())
    d["musicwright"] = VERSION
    d["warnings"] = warnings
    res = {"ok": True, "frames": d["frames"], "fps": a.fps, "duration_s": d["duration_s"], "bands": len(d["bands"]),
           "onsets": len(d["onsets"]), "beats": len(d["beats"]), "tempo_bpm": d["tempo_bpm"], "warnings": warnings}
    if a.json:
        dst = out_file(a.json, p)
        dst.write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
        res["out"] = str(dst.resolve())
    else:
        res["envelopes"] = d
    return res



# stemcheck: do the stems add back up to the mix? Mixture consistency as a separation check, after
# arXiv:2610.17821 (FLOMSS), which judges generative separators on whether their stems sum to the input.
STEMCHECK_BANDS = (("low", "lowpass=f=250"), ("mid", "highpass=f=250,lowpass=f=4000"), ("high", "highpass=f=4000"))
STEMCHECK_RESIDUAL_DB = -15.0  # residual above this: the stems lost or invented content
STEMCHECK_BLEED = 0.6          # envelope correlation above this: one stem's part leaks into another
STEMCHECK_SILENT_DB = -40.0    # a stem holding less of the mix's energy than this is near silent
STEMCHECK_ENV_RATE = 1000      # squared signal resampled to this rate, then averaged per frame
STEMCHECK_FRAME = 50           # samples at ENV_RATE per frame (50 ms)


def _db_ratio(num, den, floor=-150.0):
    if den <= 0:
        return None
    return round(max(floor, 10 * math.log10(num / den)) if num > 0 else floor, 2)


def _stem_energy_series(inputs, rate, band_filter, outputs, tmpd):
    """One ffmpeg run. inputs[0] is the mix, the rest are stems. outputs names the series wanted:
    'mix', 'residual' (mix minus the sum of stems), 'sum' (sum of stems), or a stem index 1..N.
    Each comes back as per-frame mean energy (both channels summed), so the arithmetic is linear end to end."""
    n = len(inputs)
    norm = f"aresample={rate},aformat=sample_fmts=flt:channel_layouts=stereo" + ("," + band_filter if band_filter else "")
    uses = {i: 0 for i in range(n)}
    for o in outputs:
        if o == "mix":
            uses[0] += 1
        elif o == "residual":
            for i in range(n):
                uses[i] += 1
        elif o == "sum":
            for i in range(1, n):
                uses[i] += 1
        else:
            uses[o] += 1
    parts, pads = [], {i: [] for i in range(n)}
    for i in range(n):
        k = uses[i]
        if not k:
            continue
        labels = [f"i{i}_{j}" for j in range(k)]
        parts.append(f"[{i}:a]{norm}" + (f",asplit={k}" if k > 1 else "") + "".join(f"[{x}]" for x in labels))
        pads[i] = labels
    energy = f"aeval=val(0)*val(0)|val(1)*val(1):c=stereo,pan=mono|c0=c0+c1,aresample={STEMCHECK_ENV_RATE}"
    maps = []
    for oi, o in enumerate(outputs):
        tag = f"o{oi}"
        if o == "mix":
            parts.append(f"[{pads[0].pop()}]{energy}[{tag}]")
        elif o in ("residual", "sum"):
            first = 0 if o == "residual" else 1
            ins = []
            for i in range(first, n):
                src = pads[i].pop()
                if o == "residual" and i > 0:
                    parts.append(f"[{src}]aeval=-val(0)|-val(1):c=stereo[neg{oi}_{i}]")
                    src = f"neg{oi}_{i}"
                ins.append(f"[{src}]")
            if len(ins) == 1:
                parts.append(f"{ins[0]}{energy}[{tag}]")
            else:
                parts.append("".join(ins) + f"amix=inputs={len(ins)}:normalize=0:duration=shortest:dropout_transition=0,{energy}[{tag}]")
        else:
            parts.append(f"[{pads[o].pop()}]{energy}[{tag}]")
        maps.append((o, tag, Path(tmpd) / f"{uuid.uuid4().hex}.f32"))
    args = ["-y"]
    for p in inputs:
        args += ["-i", str(p)]
    args += ["-filter_complex", ";".join(parts)]
    for _, tag, raw in maps:
        args += ["-map", f"[{tag}]", "-f", "f32le", "-c:a", "pcm_f32le", str(raw)]
    ffmpeg(args)
    res = {}
    for o, _, raw in maps:
        b = array("f")
        b.frombytes(raw.read_bytes())
        if sys.byteorder == "big":
            b.byteswap()
        raw.unlink()
        frames = [max(0.0, sum(b[i:i + STEMCHECK_FRAME]) / len(b[i:i + STEMCHECK_FRAME]))
                  for i in range(0, len(b) - STEMCHECK_FRAME // 2, STEMCHECK_FRAME)] or [0.0]
        res[o] = frames
    m = min(len(v) for v in res.values())
    return {k: v[:m] for k, v in res.items()}


def envelope_corr(a, b, floor_db=-60.0):
    """Pearson correlation of two log-energy envelopes, each floored floor_db under its own loudest frame."""
    def logs(x):
        top = max(x) if x else 0.0
        if top <= 0:
            return None
        lo = top * 10 ** (floor_db / 10)
        return [10 * math.log10(max(v, lo)) for v in x]
    la, lb = logs(a), logs(b)
    if la is None or lb is None or len(la) < 3:
        return None
    n = min(len(la), len(lb))
    la, lb = la[:n], lb[:n]
    ma, mb = sum(la) / n, sum(lb) / n
    va = sum((v - ma) ** 2 for v in la)
    vb = sum((v - mb) ** 2 for v in lb)
    if va <= 0 or vb <= 0:
        return None
    return round(sum((x - ma) * (y - mb) for x, y in zip(la, lb)) / math.sqrt(va * vb), 3)


def cmd_stemcheck(a):
    """Residual of mix minus the sum of the stems, overall and per band; each stem's share; pairwise bleed."""
    mix = need_file(a.mix)
    stems = [need_file(s) for s in a.stems]
    if a.rate < 8000 or a.rate > 192000:
        raise MwError("--rate must be between 8000 and 192000")
    inputs = [mix] + stems
    warnings = []
    durs = [probe(p)["duration_s"] or 0.0 for p in inputs]
    if max(durs) - min(durs) > 0.1:
        warnings.append(f"lengths differ by {max(durs) - min(durs):.2f} s; compared over the shortest. "
                        "A stem that starts late or was trimmed shows up as residual")
    tmpd = Path(tempfile.mkdtemp(prefix="mw_stem_"))
    try:
        full = _stem_energy_series(inputs, a.rate, None, ["mix", "residual", "sum"] + list(range(1, len(inputs))), tmpd)
        bands = {name: _stem_energy_series(inputs, a.rate, flt, ["mix", "residual"], tmpd) for name, flt in STEMCHECK_BANDS}
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    em, er, es = sum(full["mix"]), sum(full["residual"]), sum(full["sum"])
    if em <= 0:
        raise MwError("the mix is silent")
    flags = []
    residual_db = _db_ratio(er, em)
    # one gain for all stems that best explains the mix: tells a level change apart from lost content
    cross = (em + es - er) / 2
    best_gain = cross / es if es > 0 else None
    fitted = max(0.0, em - cross * cross / es) if es > 0 else em
    fitted_db = _db_ratio(fitted, em)
    if residual_db > a.residual:
        if fitted_db is not None and fitted_db <= a.residual and best_gain and abs(20 * math.log10(abs(best_gain))) > 1:
            flags.append(f"stems are scaled: the mix is {20 * math.log10(abs(best_gain)):+.1f} dB from their sum; with that gain the residual is {fitted_db} dB")
        else:
            flags.append(f"stems do not sum to the mix (residual {residual_db} dB, above {a.residual}): lost or invented content")
    band_rows = []
    for name, _ in STEMCHECK_BANDS:
        b = bands[name]
        bm, br = sum(b["mix"]), sum(b["residual"])
        row = {"band": name, "mix_share_db": _db_ratio(bm, em), "residual_db": _db_ratio(br, bm) if bm > 0 else None,
               "residual_of_mix_db": _db_ratio(br, em)}
        row["flag"] = bool(row["residual_db"] is not None and row["residual_db"] > a.residual and row["mix_share_db"] > -30)
        if row["flag"]:
            flags.append(f"{name} band: residual {row['residual_db']} dB of that band; a part is missing or added there")
        band_rows.append(row)
    stem_rows = []
    for i, p in enumerate(stems, 1):
        e = sum(full[i])
        row = {"stem": p.name, "share_db": _db_ratio(e, em), "share_pct": round(100 * e / em, 1)}
        row["silent"] = row["share_db"] is None or row["share_db"] < STEMCHECK_SILENT_DB
        if row["silent"]:
            flags.append(f"{p.name} is near silent ({row['share_db']} dB of the mix)")
        stem_rows.append(row)
    pairs = []
    for i in range(1, len(inputs)):
        for j in range(i + 1, len(inputs)):
            c = envelope_corr(full[i], full[j])
            quiet = stem_rows[i - 1]["silent"] or stem_rows[j - 1]["silent"]
            row = {"a": stems[i - 1].name, "b": stems[j - 1].name, "corr": c,
                   "flag": bool(c is not None and c > a.bleed and not quiet)}
            if quiet:
                row["skipped"] = "a near-silent stem holds only leakage, so its envelope follows whatever leaks"
            if row["flag"]:
                flags.append(f"{row['a']} and {row['b']} rise and fall together (envelope corr {c}, above {a.bleed}): likely bleed")
            pairs.append(row)
    res = {"ok": True, "command": "stemcheck", "mix": str(mix.resolve()), "stems": len(stems),
           "seconds": round(len(full["mix"]) * STEMCHECK_FRAME / STEMCHECK_ENV_RATE, 2),
           "residual_db": residual_db, "best_gain": round(best_gain, 4) if best_gain is not None else None,
           "gain_fitted_residual_db": fitted_db, "bands": band_rows, "stems_detail": stem_rows, "bleed": pairs,
           "thresholds": {"residual_db": a.residual, "bleed_corr": a.bleed, "silent_db": STEMCHECK_SILENT_DB},
           "flags": flags, "warnings": warnings, "pass": not flags,
           "note": "residual = energy(mix - sum of stems) / energy(mix). Near -inf: the stems rebuild the mix. Above the threshold: "
                   "the separator dropped or invented content (generative separators hallucinate). Bleed is envelope correlation, a proxy: "
                   "parts that play in time together correlate a little on their own; listen before blaming the separator"}
    if a.json:
        dst = out_file(a.json, *inputs)
        dst.write_text(json.dumps(res, indent=1), encoding="utf-8")
        res["out"] = str(dst.resolve())
    return res


def parse_shape(spec, dur):
    """'0:-30,50%:-14,end:-24' -> sorted [(seconds, LUFS)]; times in seconds, percent of the take, or 'end'.
    A point past the end of the take keeps its time: pulled back to the end it would bend the target before it."""
    pts = []
    for part in spec.split(","):
        t, _, v = part.strip().rpartition(":")
        if not t:
            raise MwError(f"--shape point {part!r} needs time:lufs")
        t = t.strip().lower()
        s = dur if t == "end" else dur * float(t[:-1]) / 100 if t.endswith("%") else float(t)
        pts.append((max(s, 0.0), float(v)))
    if len(pts) < 2:
        raise MwError("--shape needs at least two points")
    return sorted(pts)


def shape_at(pts, t):
    if t <= pts[0][0]:
        return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t <= t1:
            return v0 if t1 == t0 else v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return pts[-1][1]


def short_term_series(path):
    """Short-term loudness (3 s window) once a second, from ebur128's frame log."""
    err = ffmpeg(["-nostdin", "-v", "verbose", "-i", str(path), "-af", "ebur128=framelog=verbose", "-f", "null", "-"]).stderr
    st = [float(m.group(1)) for m in re.finditer(r"\bt:\s*[\d.]+\s+TARGET.*?\bS:\s*(-?[\d.]+|-inf)", err)]
    return [v if math.isfinite(v) else -120.0 for v in st[9::10]]  # one row per 100 ms; keep the one ending each second


def cmd_curve(a):
    rows, warn = [], []
    for f in a.files:
        path = need_file(f)
        dur = probe(path)["duration_s"]
        pts = parse_shape(a.shape, dur)
        sec = [(i + 1, v) for i, v in enumerate(short_term_series(path)) if i + 1 >= 3 and v > -70]  # full window from 3 s; skip silence
        if len(sec) < 3:
            raise MwError(f"{path}: under 3 s of measurable short-term loudness")
        tgt = [shape_at(pts, t) for t, _ in sec]
        diff = [v - g for (_, v), g in zip(sec, tgt)]
        off = 0.0 if a.absolute else sum(diff) / len(diff)  # mastering sets the level, so fit the shape
        err = [d - off for d in diff]
        rms = math.sqrt(sum(e * e for e in err) / len(err))
        xs = [v for _, v in sec]
        mx, my = sum(xs) / len(xs), sum(tgt) / len(tgt)
        sxy = sum((x - mx) * (y - my) for x, y in zip(xs, tgt))
        sxx, syy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in tgt)
        spans = []
        for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
            e = [err[i] for i, (t, _) in enumerate(sec) if t0 <= t <= t1]
            if e and t1 > t0 and t0 < dur:  # two points at one time are a step, not a span
                spans.append({"from_s": round(t0, 1), "to_s": round(t1, 1), "target_lufs": [v0, v1],
                              "mean_error_lu": round(sum(e) / len(e), 1)})
        worst = max(range(len(err)), key=lambda i: abs(err[i]))
        if pts[-1][0] > dur + 0.5:
            warn.append(f"--shape runs to {pts[-1][0]:g} s but {path.name} lasts {dur:g} s: it is compared up to its end only")
        rows.append({"file": str(path), "duration_s": dur, "offset_lu": round(off, 1), "rms_error_lu": round(rms, 2),
                     "correlation": round(sxy / math.sqrt(sxx * syy), 2) if sxx > 0 and syy > 0 else None,
                     "worst_s": sec[worst][0], "worst_error_lu": round(err[worst], 1), "spans": spans})
    rows.sort(key=lambda x: x["rms_error_lu"])
    for i, x in enumerate(rows, 1):
        x["rank"] = i
    return {"ok": True, "shape": a.shape, "absolute": a.absolute, "takes": rows, "warnings": warn,
            "reading": "rank 1 follows the shape best. rms_error_lu is the miss after removing the level offset (--absolute keeps it): "
                       "under about 2 LU follows the curve, over 4 does not. mean_error_lu per span says where: plus is too loud there, "
                       "minus too quiet. correlation near 1 means it rises and falls with the target even when the depth differs. "
                       "Short-term loudness lags up to 3 s, so a hit in the shape reads late; the first 3 s are skipped"}


def power_mean_db(env, idx):
    if not idx:
        return None
    p = sum(10 ** (env[i] / 10) for i in idx) / len(idx)
    return round(10 * math.log10(p), 1) if p > 1e-12 else -120.0


def cmd_answer(a):
    tmpd = Path(tempfile.mkdtemp(prefix="mw_answer_"))
    try:
        part = envelope_db(need_file(a.part), tmpd)
        lead = envelope_db(need_file(a.lead), tmpd)
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    n = min(len(part), len(lead))
    part, lead = part[:n], lead[:n]
    ref = sorted(lead)[int(0.95 * (n - 1))] if n else -120.0
    thr = max(ref - a.below, -60.0)
    on = [lead[i] > thr for i in range(n)]
    if not any(on):
        raise MwError("the lead is silent throughout; check --lead")
    first, last = on.index(True), n - 1 - on[::-1].index(True)
    under = [i for i in range(n) if on[i]]
    rests = [i for i in range(first, last + 1) if not on[i]]
    tail = list(range(last + 1, n))
    du, dr, dt = power_mean_db(part, under), power_mean_db(part, rests), power_mean_db(part, tail)
    gap = round(dr - du, 1) if du is not None and dr is not None else None
    pthr = max(sorted(part)[int(0.95 * (n - 1))] - a.below, -60.0)
    fill = round(sum(part[i] > pthr for i in rests) / len(rests), 2) if rests else None
    shape = None if gap is None else ("answers (louder in the lead's rests)" if gap >= 3 else
                                      "doubles (quieter in the rests)" if gap <= -3 else "plays along (same level under and between)")
    return {"ok": True, "part": str(a.part), "lead": str(a.lead), "lead_threshold_db": round(thr, 1),
            "lead_active_share": round(len(under) / n, 2), "part_under_lead_db": du, "part_in_rests_db": dr,
            "part_in_tail_db": dt, "rests_minus_under_db": gap, "part_active_in_rests": fill, "shape": shape,
            "next": "to make a part answer, duck it under the lead: mw.py duck PART --under LEAD --stem --out answer.wav, then measure again"}


# ---------------------------------------------------------------- mix checks: mixcheck, compare, preview, monobass

MIX_BANDS = (("sub", 20, 60), ("bass", 60, 250), ("lowmid", 250, 500), ("mid", 500, 2000),
             ("presence", 2000, 5000), ("sibilance", 5000, 10000), ("air", 10000, 16000))
MIX_RATE = 48000
MID, SIDE = "pan=mono|c0=0.5*c0+0.5*c1,", "pan=mono|c0=0.5*c0-0.5*c1,"


def note_hz(name):
    return 440.0 * 2 ** ((notation.parse_pitch_name(name) - 69) / 12.0)


# harvestwright: mixing-audio-concepts-practices-and-tools Izhaki, Mixing Audio 4th ed., ch. 7 tier A 2027-01-02
SIDES = (("all", 0, 24000), ("low", 0, 250), ("lowmid", 250, 2000), ("highmid", 2000, 6000), ("high", 6000, 24000))
LEAN_DB, LEAN_BAND_DB = 2.0, 5.0


def lean_of(s, act):
    """Right minus left in dB over the active seconds, whole and per band; a band too faint to hear is None."""
    def mean(key):  # a side that is silent for a while counts as silent there, so not pmean
        return 10 * math.log10(sum(10 ** (s[key][i] / 10) for i in act) / len(act) + 1e-12)
    lvl = {k: (mean("L" + k), mean("R" + k)) for k, _, _ in SIDES}
    top = max(lvl["all"])
    out = {k: round(max(-60.0, min(60.0, r - x)), 1) if max(x, r) > top - 25 else None for k, (x, r) in lvl.items()}
    return out.pop("all"), out


def lean_pullers(lean, bands):
    """The bands that evening the whole file out would push over to the other side: then one part leans, not the mix."""
    return [b for b, v in bands.items() if v is not None and abs(v - lean) > max(abs(v), LEAN_DB)]


def mix_series(path, below_hz=None):
    """One ffmpeg pass: per-second RMS (dB) of the mid signal in each band, of mid and side (full and under
    120 Hz) and of each side (full and above 250 Hz), and short-term loudness every second, plus integrated loudness and true peak."""
    def band(lo, hi):
        return f"highpass=f={lo},highpass=f={lo}," * (lo > 0) + f"lowpass=f={hi},lowpass=f={hi}," * (hi < MIX_RATE / 2)
    chains = [(n, MID + band(lo, hi)) for n, lo, hi in MIX_BANDS]
    chains += [("body", MID + band(200, 2000)), ("M", MID), ("S", SIDE),
               ("Mlow", MID + band(0, 120)), ("Slow", SIDE + band(0, 120))]
    if below_hz:
        chains.append(("below", MID + band(0, round(below_hz, 1))))
    n = len(chains) + len(SIDES) + 1
    # loudness and true peak read the file as it is, like measure (each branch resamples, or the stereo layout
    # spreads back up the split and a mono file's true peak reads 3 dB low)
    fc = (f"[0:a]asplit[r][x];[r]aresample={MIX_RATE}[raw];[x]aresample={MIX_RATE},aformat=channel_layouts=stereo,asplit={n - 1}"
          + "".join(f"[s{i}]" for i in range(n - 1)))
    for i, (name, pre) in enumerate(chains):
        fc += (f";[s{i}]{pre}asetnsamples=n={MIX_RATE},astats=metadata=1:reset=1:measure_perchannel=none:"
               f"measure_overall=RMS_level,ametadata@{name}=print:key=lavfi.astats.Overall.RMS_level,anullsink")
    for i, (name, lo, hi) in enumerate(SIDES, len(chains)):  # left and right of the same stream
        fc += (f";[s{i}]{band(lo, hi)}asetnsamples=n={MIX_RATE},astats=metadata=1:reset=1:measure_overall=none:measure_perchannel=RMS_level,"
               f"ametadata@L{name}=print:key=lavfi.astats.1.RMS_level,ametadata@R{name}=print:key=lavfi.astats.2.RMS_level,anullsink")
    fc += ";[raw]ebur128=metadata=1:peak=true,ametadata@st=print:key=lavfi.r128.S"
    src = need_file(path)
    p = ffmpeg(["-nostdin", "-i", str(src), "-filter_complex", fc, "-f", "null", "-"], check=False)
    whole_src = None
    if p.returncode and "best_input" in p.stderr:
        # some builds (static 7.0.2) abort when the 48 kHz stream does not end on a whole second: pad a copy and retry
        tmpd = Path(tempfile.mkdtemp(prefix="mw_mix_"))
        try:
            info = probe(src)
            whole = max(1, math.ceil(info["duration_s"] - 0.001)) * MIX_RATE
            pad = tmpd / "padded.wav"
            codec = "pcm_s16le" if info["codec"] == "pcm_s16le" else "pcm_f32le"  # the filters run in the input's format
            ffmpeg(["-y", "-i", str(src), "-af", f"aresample={MIX_RATE},apad=whole_len={whole},atrim=end_sample={whole}",
                    "-c:a", codec, str(pad)])
            p = ffmpeg(["-nostdin", "-i", str(pad), "-filter_complex", fc, "-f", "null", "-"])
            # the padding's silence lowers integrated loudness (-9.1 against -8.9 on a 3.5 s file): read it from the original
            whole_src = ffmpeg(["-nostdin", "-i", str(src), "-af", f"aresample={MIX_RATE},ebur128=peak=true", "-f", "null", "-"])
        finally:
            shutil.rmtree(tmpd, ignore_errors=True)
    elif p.returncode:
        raise MwError(f"ffmpeg failed ({p.returncode}): " + "\n".join(p.stderr.strip().splitlines()[-6:]))
    err = p.stderr
    s = {}
    for m in re.finditer(r"\[ametadata@(\w+) @ [^\]]+\] lavfi\.[\w.]+=(\S+)", err):
        try:
            v = float(m.group(2))
        except ValueError:
            v = -120.0
        s.setdefault(m.group(1), []).append(v if math.isfinite(v) else -120.0)
    s["st"] = s.get("st", [])[9::10]  # ebur128 reports every 100 ms; keep one a second
    if whole_src:  # drop the seconds that reach into the padding
        s["st"] = s["st"][:max(1, int(probe(src)["duration_s"]))]
    loud_err = whole_src.stderr if whole_src else err
    summ = loud_err[loud_err.rfind("Summary:"):]
    mi, mt = re.search(r"I:\s+(-?[\d.]+) LUFS", summ), re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ)
    if not s.get("M") or not mi:
        raise MwError(f"could not measure {path} (silent or too short?)")
    return s, float(mi.group(1)), float(mt.group(1)) if mt else None


def pmean(vals):
    """Power mean of dB values, skipping silence."""
    vals = [v for v in vals if v > -119]
    return 10 * math.log10(sum(10 ** (v / 10) for v in vals) / len(vals)) if vals else -120.0


def mixcheck_of(path, lowest=None):
    below = note_hz(lowest) * 2 ** (-2 / 12) if lowest else None  # a whole tone under the lowest note
    s, lufs, tp = mix_series(path, below)
    n = len(s["M"])
    full = [pmean([a, b]) + 3.01 for a, b in zip(s["M"], s["S"])]  # mid + side power = the mean channel power
    loud = sorted(full)[int(0.95 * (n - 1))]
    act = [i for i in range(n) if full[i] > loud - 30] or list(range(n))
    ref = pmean([s["M"][i] for i in act])
    bands = {b: round(pmean([s[b][i] for i in act]) - ref, 1) for b, _, _ in MIX_BANDS}
    mud = round(bands["lowmid"] - (bands["bass"] + bands["mid"]) / 2, 1)
    pres = sorted(s["presence"][i] - s["body"][i] for i in act)
    presence = round(pres[len(pres) // 2], 1)

    def corr(mk, sk, idx):
        m2, s2 = (sum(10 ** (s[k][i] / 10) for i in idx) for k in (mk, sk))
        return (m2 - s2) / (m2 + s2) if m2 + s2 > 0 else 1.0
    c_full = corr("M", "S", act)
    low_idx = [i for i in act if max(s["Mlow"][i], s["Slow"][i]) > loud - 30]  # a faint residue is no low end
    c_low = corr("Mlow", "Slow", low_idx) if low_idx else None
    fold = 10 * math.log10(max(1e-9, (1 + c_full) / 2))  # mono fold against the stereo level, in dB
    st = s["st"]
    heard = sorted(v for v in st if v > -70)
    pct = (lambda q: round(heard[int(q * (len(heard) - 1))], 1)) if heard else (lambda q: None)
    spread = round(pct(0.9) - pct(0.1), 1) if heard else 0.0
    w = min(10, len(st)) or 1
    at = max(range(max(1, len(st) - w + 1)), key=lambda i: pmean(st[i:i + w])) if st else 0
    tenths = [round(pmean(st[int(k * len(st) / 10):max(int((k + 1) * len(st) / 10), int(k * len(st) / 10) + 1)]), 1)
              for k in range(10)] if len(st) >= 10 else []
    plr = round(tp - lufs, 1) if tp is not None else None
    psr = round(tp - max(st), 1) if tp is not None and st else None
    row = {"file": str(path), "duration_s": probe(need_file(path))["duration_s"], "lufs_i": lufs, "true_peak_dbtp": tp, "plr_db": plr, "psr_db": psr,
           "contour": {"short_term_p10": pct(0.1), "short_term_median": pct(0.5), "short_term_p90": pct(0.9),
                       "spread_lu": spread, "loudest_10s_at_s": at, "by_tenth_lufs": tenths},
           "bands_db": bands, "lowmid_excess_db": mud, "presence_db": presence,
           "stereo": {"correlation": round(c_full, 2), "low_correlation": round(c_low, 2) if c_low is not None else None,
                      "mono_fold_db": round(fold, 1)}}
    flags = []

    def flag(code, says, fix):
        flags.append({"code": code, "says": says, "try": fix})
    if plr is not None and plr < 8:
        flag("OVER-LIMITED", f"peak-to-loudness ratio {plr} dB (under 8): squashed; after streaming normalisation it plays duller, not louder",
             "master to the destination preset without extra limiting, or re-roll; never add compression to AI output")
    if n > 90 and spread < 2:
        flag("FLAT", f"short-term loudness varies {spread} LU over {n} s: no section contrast or arc",
             "right for a steady game bed; otherwise sections with their own density (musicwright-compose), or mix --automate 1-3 dB per section")
    if mud > 3 and bands["bass"] > -15:  # with no bass part (a solo) the average is meaningless
        flag("MUDDY", f"250-500 Hz sits {mud} dB above the bass and mid bands' average",
             "with stems, cut 250-500 Hz on the pad or keys (not the bass); in a prompt, ask for fewer sustained low-mid parts")
    if presence > -10:
        flag("BRIGHT", f"2-5 kHz is {presence} dB against 200 Hz-2 kHz for half the playing time (one blind pair: a take at -7.6 was heard as slightly tiring, not harsh)",
             "listen for fatigue at a moderate level; under dialogue keep this band low; darken background stems (mix --shelves)")
    if c_full < 0:
        flag("MONO-LOSS", f"more side than mid (correlation {round(c_full, 2)}): a mono speaker plays it {round(-fold, 1)} dB quieter and thinner",
             "check on a phone speaker; if it must work in mono, re-roll or rebuild from stems")
    if c_low is not None and c_low < 0.7:
        flag("LOW-WIDE", f"below 120 Hz the channels disagree (correlation {round(c_low, 2)})",
             "mw.py monobass IN --out OUT folds the lows to mono and leaves the rest as it is")
    lean, lean_bands = lean_of(s, act)
    row["stereo"].update(lean_db=lean, lean_bands_db=lean_bands)
    part = max((b for b in lean_bands if lean_bands[b] is not None), key=lambda b: abs(lean_bands[b]), default=None)
    if lean is not None and abs(lean) > LEAN_DB:
        alone = lean_pullers(lean, lean_bands)
        flag("LEAN", f"the {'right' if lean > 0 else 'left'} side is {abs(lean)} dB louder over the whole file"
             + (f", and most of it in {dict((k, f'{lo}-{hi} Hz') for k, lo, hi in SIDES)[part]}" if alone else ""),
             "meant that way (a duet, a layered part)? leave it. With stems, pan the part that pulls nearer the middle or answer it on the "
             "other side; without, " + ("re-roll: one part leans, and evening the sides would push the rest over to the other one" if alone else
                                       "mw.py edit IN --lean auto --out OUT evens the sides (what sits in the middle moves a little too)"))
    elif part and abs(lean_bands[part]) > LEAN_BAND_DB:
        flag("LEAN", f"the sides are even as a whole, but {dict((k, f'{lo}-{hi} Hz') for k, lo, hi in SIDES)[part]} is {abs(lean_bands[part])} dB "
             f"louder on the {'right' if lean_bands[part] > 0 else 'left'}: one bright or low part sits alone on that side",
             "with stems, pan that part nearer the middle or give it an answer on the other side; a level change cannot mend it")
    if below:
        lvl = round(pmean([s["below"][i] for i in act]) - ref, 1)
        row["below_lowest"] = {"note": lowest, "under_hz": round(below, 1), "level_db": lvl}
        if lvl > -15:
            flag("BELOW-RANGE", f"energy under {lowest} at {lvl} dB against the whole: a part lower than the named instrument can play",
                 "for a solo brief, re-roll the seed; a drone or bass under a solo is the usual intruder")
    row["flags"] = flags
    return row


MIXCHECK_READING = ("pointers for what to listen to, not verdicts: analysers miss timing and character. "
                    "bands_db are each band's level against the whole mid signal; plr_db is true peak minus integrated loudness; "
                    "mono_fold_db is the level lost when both channels are summed")


def cmd_mixcheck(a):
    return {"ok": True, "files": [mixcheck_of(f, a.lowest) for f in a.files], "reading": MIXCHECK_READING}


def cmd_compare(a):
    take, ref = mixcheck_of(a.take, a.lowest), mixcheck_of(a.ref, a.lowest)
    diff = {"lufs_i": round(take["lufs_i"] - ref["lufs_i"], 1),
            "plr_db": None if None in (take["plr_db"], ref["plr_db"]) else round(take["plr_db"] - ref["plr_db"], 1),
            "spread_lu": round(take["contour"]["spread_lu"] - ref["contour"]["spread_lu"], 1),
            "bands_db": {b: round(take["bands_db"][b] - ref["bands_db"][b], 1) for b in take["bands_db"]},
            "correlation": round(take["stereo"]["correlation"] - ref["stereo"]["correlation"], 2)}
    return {"ok": True, "take": take, "ref": ref, "take_minus_ref": diff,
            "reading": "bands are relative, so the loudness gap does not move them; a louder take sounds better to every listener: "
                       "rank only on matched copies (mw.py preview). Use the reference for the concept, not to copy its spectrum. "
                       + MIXCHECK_READING}


def chain_loudness(path, chain):
    """Integrated loudness and true peak of a file after a filter chain."""
    err = ffmpeg(["-nostdin", "-i", str(path), "-af", (chain + "," if chain else "") + "ebur128=peak=true", "-f", "null", "-"]).stderr
    summ = err[err.rfind("Summary:"):]
    mi, mt = re.search(r"I:\s+(-?[\d.]+) LUFS", summ), re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ)
    if not mi:
        raise MwError(f"no measurable loudness in {path}")
    return float(mi.group(1)), float(mt.group(1)) if mt else None


PREVIEW_AS = {"normal": "",
              "phone": "pan=mono|c0=0.5*c0+0.5*c1,highpass=f=300,highpass=f=300,lowpass=f=6000,lowpass=f=6000,pan=stereo|c0=c0|c1=c0",
              "quiet": ""}


def cmd_preview(a):
    files = [need_file(f) for f in a.files]
    chain = PREVIEW_AS[a.as_]
    meas = [chain_loudness(f, chain) for f in files]
    # one level for every copy: the target, or lower when a copy would peak over -1 dBTP with plain gain
    room = min((-1.0 - tp + li) for li, tp in meas if tp is not None) if any(tp is not None for _, tp in meas) else a.lufs
    target = round(min(a.lufs, room), 1)
    shift = -20.0 if a.as_ == "quiet" else 0.0
    order = list(range(len(files)))
    if a.blind:
        import random
        random.Random(a.seed).shuffle(order)
    od = Path(a.out)
    od.mkdir(parents=True, exist_ok=True)
    rows, key, used = [], {}, set()
    for pos, i in enumerate(order):
        f, (li, tp) = files[i], meas[i]
        name = f"take_{chr(65 + pos)}" if a.blind else free_name(f"{slug(f.stem)}_{a.as_}", used)
        dst = out_file(od / f"{name}.wav", *files)
        g = round(target - li + shift, 2)
        ffmpeg(["-nostdin", "-y", "-i", str(f), "-af", (chain + "," if chain else "") + f"volume={g}dB",
                "-ar", str(MIX_RATE)] + out_codec(dst) + [str(dst)])
        rows.append({"preview": str(dst.resolve()), "gain_db": g, "source_lufs": li, **({} if a.blind else {"file": str(f)})})
        key[name] = str(f)
    res = {"ok": True, "as": a.as_, "matched_lufs": round(target + shift, 1), "previews": rows,
           "reading": "every copy plays at one loudness, so the louder take no longer wins by being louder; rank on these, never on the raw takes"}
    if a.blind:
        kf = od.resolve().parent / f"{od.resolve().name}_blind_key.json"  # beside the folder, not in it: the listener opens the folder
        write_lf(kf, json.dumps(key, indent=1) + "\n")
        res["key_file"] = str(kf.resolve())
        res["previews"] = [{k: v for k, v in r.items() if k != "source_lufs"} for r in rows]
        res["reading"] += "; the key file (beside the folder, not in it) maps letters to takes: do not open it until the listener has ranked them"
    if target < a.lufs:
        res["note"] = f"matched at {target} LUFS, under the asked {a.lufs}, so no copy peaks over -1 dBTP without a limiter"
    return res


def cmd_monobass(a):
    src = need_file(a.input)
    dst = out_file(a.out, src)
    # Linkwitz-Riley crossover (two Butterworth stages each side): high-passed L and R plus the low-passed mid in both.
    # LR4 halves sum flat, so the only change besides the mono lows is one all-pass phase turn. Subtracting a
    # low-passed side instead leaves the filter's phase lag behind and widened the lows on a real render (L-003).
    hp, lp = f"highpass=f={a.hz},highpass=f={a.hz}", f"lowpass=f={a.hz},lowpass=f={a.hz}"
    fc = (f"[0:a]aformat=channel_layouts=stereo,asplit[a][b];[a]{hp}[h];[b]{MID}{lp}[l];"
          f"[h][l]amerge=inputs=2,pan=stereo|c0=c0+c2|c1=c1+c2[o]")
    before = mixcheck_of(src)
    ffmpeg(["-nostdin", "-y", "-i", str(src), "-filter_complex", fc, "-map", "[o]"] + out_codec(dst) + [str(dst)])
    after, warn = mixcheck_of(dst), []
    loop = keep_loop(src, dst, warn)
    return {"ok": True, "out": str(dst.resolve()), "hz": a.hz, **({"loop_points": loop} if loop else {}),
            "before": before["stereo"], "after": after["stereo"], "warnings": warn,
            "next": "listen: the low end should sit centred and firmer; nothing above the crossover changes"}


def synth_ir(path, seconds=2.5, power=2.2, seed=7, rate=48000, bright=9000.0, dark=1500.0):
    """Stereo reverb impulse from seeded noise (produce's mixing.md recipe): (1 - t/T)^p decay, a one-pole
    lowpass gliding from bright to dark. Returns the Schroeder RT60 (T30 extrapolated) of the left side."""
    import random
    n = int(seconds * rate)
    chans = []
    for side in (0, 1):
        rng, y, out = random.Random(seed * 2 + side), 0.0, []
        for i in range(n):
            t = i / n
            fc = bright * (dark / bright) ** t
            y += (1 - math.exp(-2 * math.pi * fc / rate)) * ((rng.random() * 2 - 1) - y)
            out.append(y * (1 - t) ** power)
        pk = max(abs(v) for v in out) or 1.0
        chans.append([v / pk for v in out])
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(array("h", [int(32767 * c[i]) for i in range(n) for c in chans]).tobytes())
    e = [v * v for v in chans[0]]
    tot, acc, t5, t35 = sum(e), sum(e), None, None
    for i, v in enumerate(e):
        lv = 10 * math.log10(max(acc / tot, 1e-12))
        if t5 is None and lv <= -5:
            t5 = i
        if lv <= -35:
            t35 = i
            break
        acc -= v
    return round(2 * (t35 - t5) / rate, 2) if t5 is not None and t35 is not None else None


def cmd_reverb(a):
    src = need_file(a.input)
    dst = out_file(a.out, src)
    tmpd = Path(tempfile.mkdtemp(prefix="mw_reverb_"))
    try:
        ir = out_file(a.ir_out, src) if a.ir_out else tmpd / "ir.wav"
        rt60 = synth_ir(ir, a.seconds, a.power, a.seed)
        # afir's default IR norm left the wet path about 43 dB under the dry on a test phrase; irnorm=2 keeps it
        # near the dry level, so --wet means what it says. A gentle compressor on the wet bus holds big hits back.
        fc = (f"[0:a]aformat=channel_layouts=stereo,apad=pad_dur={a.seconds}[x];[x]asplit[d][w];"
              f"[w][1:a]afir=irnorm=2:irgain=1,acompressor=threshold=0.5:ratio=6[f];"
              f"[d]volume={1 - a.wet}[dd];[f]volume={a.wet}[ff];[dd][ff]amix=inputs=2:normalize=0:duration=first[o]")
        ffmpeg(["-nostdin", "-y", "-i", str(src), "-i", str(ir), "-filter_complex", fc, "-map", "[o]"] + out_codec(dst) + [str(dst)])
    finally:
        if not a.ir_out:
            shutil.rmtree(tmpd, ignore_errors=True)
    m = measure_file(dst)
    return {"ok": True, "out": str(dst.resolve()), "ir": str(Path(a.ir_out).resolve()) if a.ir_out else None,
            "rt60_s": rt60, "seed": a.seed, "wet": a.wet,
            "measure": {k: m[k] for k in ("duration_s", "lufs_i", "true_peak_dbtp")},
            "next": "listen beside the dry file on matched copies (mw.py preview); the same seed is the same room"}


# ---------------------------------------------------------------- notation: render, notate, transcribe

SCORE_EXT = {".abc": "abc", ".mid": "midi", ".midi": "midi", ".musicxml": "musicxml", ".xml": "musicxml",
             ".txt": "tab", ".tab": "tab"}


def askwright_script():
    env = os.environ.get("MUSICWRIGHT_ASKWRIGHT") or studio_config().get("askwright")
    if env and Path(env).exists():
        return str(Path(env))
    found = sorted((Path.home() / ".claude" / "plugins" / "cache").glob("*/askwright/*/skills/askwright/scripts/ask.py"))
    return str(found[-1]) if found else None


def fluidsynth_bin():
    env = os.environ.get("MUSICWRIGHT_FLUIDSYNTH") or studio_config().get("fluidsynth")
    if env:
        return env if Path(env).exists() else None
    return shutil.which("fluidsynth")


def soundfont(arg=None):
    for cand in (arg, os.environ.get("MUSICWRIGHT_SOUNDFONT"), studio_config().get("soundfont")):
        if cand:
            if not Path(cand).exists():
                raise MwError(f"SoundFont not found: {cand}")
            return Path(cand)
    return None


def load_score(a, path):
    prog = notation.program_of(getattr(a, "program", None))
    score, kind = notation.load(need_file(path), tuning=getattr(a, "tuning", None), tab_step=getattr(a, "tab_step", None),
                                bpm=getattr(a, "bpm", None), program=prog, chords=getattr(a, "chords", False),
                                tune=getattr(a, "tune", None), root_chords=getattr(a, "root_chords", False))
    if getattr(a, "transpose", 0):
        notation.transpose(score, a.transpose)
    return score, kind


RENDER_MARK = b"made by mw.py render"


def midi_beside(dst, score):
    """The MIDI file beside a render: <name>.mid, or <name>_render.mid (_render2 ...) where a MIDI file stands that render did
    not write. Files of 0.2.0 and older carry no mark, so they count as the user's."""
    n, mid = 0, dst.with_suffix(".mid")
    while mid.exists() and (os.path.samefile(mid, score) or RENDER_MARK not in mid.read_bytes()[:4000]):
        n += 1
        mid = dst.with_name(f"{dst.stem}_render{n if n > 1 else ''}.mid")
    return mid


def cmd_render(a):
    score, kind = load_score(a, a.score)
    res = {"ok": True, "score": str(Path(a.score).resolve()), "read_as": kind, **score.summary(), "warnings": score.warnings}
    if a.check:
        res["melody"] = notation.melody_hints(score)
        res["key_fit"] = notation.key_fit(score)
        res["chord_fit"] = notation.chord_fit(score)
        res["cadence"] = notation.cadence(score)
        res["bar_lengths"] = {"ok": not score.bar_issues, "bad": score.bar_issues}
        if a.roll:
            res["roll"] = notation.piano_roll_png(score, out_file(a.roll, a.score))
        res["next"] = ("fix the warnings (a bar that is too long or short usually means a wrong note length); melody hints are "
                       "rules of thumb for lines you wrote, not errors; then render with --out")
        return res
    if not a.out:
        raise MwError("give --out (an audio file), or --check to only read the score")
    dst = out_file(a.out, a.score)
    mid = Path(a.midi) if a.midi else dst.with_suffix(".mid")
    if mid.resolve() == dst.resolve():
        raise MwError("--out is the MIDI file; give an audio file (.wav, .flac, .mp3, .ogg) and --midi for the MIDI")
    if not a.midi:
        mid = midi_beside(dst, a.score)
        if mid.stem != dst.stem:
            res["warnings"].append(f"{dst.stem}.mid was there and is not from mw.py render, so it stays; the MIDI of this render is {mid.name}")
    out_file(mid, a.score)
    notation.write_midi(score, mid, mark=RENDER_MARK)
    bent = [t for t in score.tracks if any(n.bent() for n in t.notes)]
    if bent:
        res["slides"] = {"notes": sum(1 for t in bent for n in t.notes if n.bent()), "bend_range": notation.BEND_RANGE,
                         "engine": a.slide_engine}
    fs, sf = fluidsynth_bin(), soundfont(a.sf2)
    synth = a.synth
    if synth == "auto":
        synth = "fluidsynth" if fs and sf else "builtin"
        if synth == "builtin":
            res["warnings"].append("rendered with the built-in synth (a sketch: plucked strings, simple winds and organ). "
                                   "For General MIDI instruments install FluidSynth and a SoundFont (references/notation.md)")
    tmpd = Path(tempfile.mkdtemp(prefix="mw_render_"))
    try:
        raw = tmpd / "render.wav"
        if synth == "fluidsynth":
            if not fs:
                raise MwError("FluidSynth not found: put fluidsynth on PATH or set MUSICWRIGHT_FLUIDSYNTH")
            if not sf:
                raise MwError("no SoundFont: pass --sf2, set MUSICWRIGHT_SOUNDFONT, or add \"soundfont\" to the studio config.json")
            fs_mid = mid
            if bent and a.slide_engine == "string":  # slide tracks go to the string model, the rest to FluidSynth
                rest = copy.copy(score)
                rest.tracks = [t for t in score.tracks if t not in bent]
                fs_mid = tmpd / "rest.mid"
                notation.write_midi(rest, fs_mid)
            run([fs, "-ni", "-q", "-g", str(a.gain), "-r", "48000", "-F", str(raw), str(sf), str(fs_mid)])
            res["soundfont"] = str(sf)
            if bent and a.slide_engine == "string":
                only = copy.copy(score)
                only.tracks = bent
                sl = tmpd / "slide.wav"
                notation.synth_wav(only, sl)
                mixed = tmpd / "mixed.wav"
                ffmpeg(["-y", "-i", str(raw), "-i", str(sl), "-filter_complex",
                        "[1:a]aresample=48000,volume=0.5[s];[0:a][s]amix=inputs=2:duration=longest:normalize=0",
                        str(mixed)])
                raw = mixed
                res["warnings"].append("slide line from the string model mixed under FluidSynth at -6 dB; balance it by ear")
        else:
            notation.synth_wav(score, raw)
        chain = ["-af", f"apad=pad_dur={a.tail}"] if synth == "fluidsynth" and a.tail else []
        ffmpeg(["-y", "-i", str(raw)] + chain + ["-ar", "48000", "-ac", "2"] + out_codec(dst) + [str(dst)])
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    if a.twice:
        if synth != "builtin":
            res["warnings"].append("--twice checks the built-in synth only; FluidSynth output is not promised byte-identical")
        else:
            import hashlib
            tmp2 = Path(tempfile.mkdtemp(prefix="mw_twice_"))
            try:
                hs = []
                for i in (1, 2):
                    w = tmp2 / ("r%d.wav" % i)
                    notation.synth_wav(score, w)
                    hs.append(hashlib.sha256(w.read_bytes()).hexdigest())
            finally:
                shutil.rmtree(tmp2, ignore_errors=True)
            res["determinism"] = {"same_bytes": hs[0] == hs[1], "sha256": hs[0]}
            if hs[0] != hs[1]:
                res["warnings"].append("two renders of the same score differ: the synth is not deterministic")
    if a.mp4:
        import avclip
        mp4 = out_file(a.mp4, a.score)
        tmp3 = Path(tempfile.mkdtemp(prefix="mw_clip_"))
        try:
            w16 = tmp3 / "clip.wav"
            ffmpeg(["-y", "-i", str(dst), "-ac", "1", "-ar", "44100", "-c:a", "pcm_s16le", str(w16)])
            ev = notation.clip_events(score)
            res["video"] = avclip.render(str(w16), str(mp4.resolve()), events=ev, view="roll",
                                         title=a.title or score.title or Path(a.score).stem)
            res["video"]["events"] = len(ev)
        finally:
            shutil.rmtree(tmp3, ignore_errors=True)
    m = measure_file(dst)
    res.update({"out": str(dst.resolve()), "midi": str(mid.resolve()), "synth": synth,
                "measure": {k: m[k] for k in ("duration_s", "lufs_i", "true_peak_dbtp")},
                "next": "listen, or make it sound performed with an AI cover of this render: mw.py gen --recipe acestep-rest "
                        "--task cover --src OUT --strength 0.6 --caption \"<instruments, style>\" --seeds 1,2,3 (try 0.5-0.9)"})
    return res


def cmd_spread(a):
    if len(a.scores) < 2:
        raise MwError("give two or more scores (for example procwright JSON from several seeds)")
    got = []
    for p in a.scores:
        sc, _ = load_score(a, p)
        got.append((Path(p).name, sc))
    res = {"ok": True, **notation.spread(got)}
    res["next"] = ("samey: every score has the same notes; vary the seed or the generator's knobs" if res["samey"]
                   else "compare the min/max: a narrow span or density across many seeds means a samey generator")
    return res


def cmd_arrange(a):
    m = re.fullmatch(r"(\d+)/(\d+)", a.meter.strip())
    if not m:
        raise MwError("write the meter like 4/4 or 6/8")
    parts = [x for x in re.split(r"[,\s]+", a.parts) if x]
    try:
        text = notation.arrange_mws(parts, a.chords.split(), a.bars, a.bpm, (int(m.group(1)), int(m.group(2))), a.title or "")
        score = notation.parse_mws(text)
    except notation.NotationError as e:
        raise MwError(str(e))
    dst = out_file(a.out)
    dst.write_text(text, encoding="utf-8")
    return {"ok": True, "out": str(dst.resolve()), "parts": parts, **score.summary(), "warnings": score.warnings,
            "next": "edit the parts by hand (a stock first draft), then mw.py render %s --out sketch.wav" % dst.name}


def cmd_carry(a):
    """A short played melody -> the piece it opens: an enter pass, a loop that joins itself, a lead-in under the sound effect."""
    import carry
    if bool(a.melody) == bool(a.play):
        raise MwError("give a .melody.json file, or --play 'A4:1 D4:2 ...' with --tonic, --mode and --bpm")
    try:
        if a.melody:
            mel = carry.read_melody(need_file(a.melody))
            name, home = Path(a.melody).name.replace(".melody.json", ""), Path(a.melody).resolve().parent
        else:
            mel = {"notes": carry.parse_play(a.play), "tonic": notation.parse_pitch_name(a.tonic), "mode": a.mode, "bpm": a.bpm, "meter": a.meter,
                   "instrument": a.instrument, "bloom_bars": 1, "files": {}, "bleed_s": None}
            name, home = "played", None
        if not 30 <= mel["bpm"] <= 300:
            raise MwError("the tempo must lie between 30 and 300 bpm")
        name = a.name or name
        piece = carry.compose(mel, a.seed, a.sections, a.shape, a.title or "")
        score = notation.parse_mws(piece["mws"])
    except notation.NotationError as e:
        raise MwError(str(e))
    folder = Path(a.out)
    mws = out_file(folder / (name + "_song.mws"))
    write_lf(mws, piece["mws"])
    read = carry.checks(score, piece, mel)
    bar_s = mel["meter"] * 60.0 / mel["bpm"]
    music_at = (piece["trigger_bars"] + mel["bloom_bars"]) * bar_s
    res = {"ok": True, "score": str(mws.resolve()), "bars": piece["bars"], "section_bars": piece["section_bars"], "chords": piece["chords"],
           "checks": read, "warnings": []}
    if piece["off_mode"]:
        res["warnings"].append("played notes outside the mode: %s; the harmony cannot hold them" % ", ".join(piece["off_mode"]))
    if a.check:
        res["next"] = "read the .mws, edit it if you like, then run carry again without --check"
        return res
    tmpd = Path(tempfile.mkdtemp(prefix="mw_carry_"))
    try:
        def play(text, wav):
            src = tmpd / (wav + ".mws")
            write_lf(src, text)
            r = main_result(["render", str(src), "--out", str(tmpd / (wav + ".wav")), "--synth", a.synth] + (["--sf2", a.sf2] if a.sf2 else []))
            res["synth"] = r["synth"]
            res["warnings"] += [w for w in r["warnings"] if w not in res["warnings"]]
            return tmpd / (wav + ".wav")
        # Two passes in one render: the second starts while the first still rings, so its start holds the ring of its end.
        loops = a.shape == "loop"
        body = re.sub(r"(?m)^(part [^:]+: )(.*)$", r"\1\2 \2", piece["mws"]) if loops else piece["mws"]
        raw, lead = play(body, "song"), play(piece["leadin_mws"], "leadin")
        secs = piece["seconds"]
        gain = a.lufs - (measure_file(raw)["lufs_i"] or a.lufs)
        files = {}

        def cut(src, part, start, end, extra=""):
            dst = out_file(folder / ("%s_%s.wav" % (name, part)))
            n0, n1 = round(start * 48000), round(end * 48000)
            ffmpeg(["-y", "-i", str(src), "-af", "atrim=start_sample=%d:end_sample=%d,asetpts=PTS-STARTPTS,volume=%.3fdB%s" % (n0, n1, gain, extra),
                    "-ar", "48000", "-c:a", "pcm_s24le", str(dst)])
            files[part] = dst
        if loops:
            cut(raw, "enter", 0, secs)
            # The passes share their notes, not their waveform, so the last 30 ms cross into what stands before the loop's first sample.
            n, lap, dst = round(secs * 48000), 1440, out_file(folder / (name + "_loop.wav"))
            ffmpeg(["-y", "-i", str(raw), "-filter_complex",
                    "[0:a]asplit[x][y];[x]atrim=start_sample=%d:end_sample=%d,asetpts=PTS-STARTPTS[a];[y]atrim=start_sample=%d:end_sample=%d,asetpts=PTS-STARTPTS[b];"
                    "[a][b]acrossfade=ns=%d:c1=tri:c2=tri,volume=%.3fdB" % (n, 2 * n, n - lap, n, lap, gain), "-ar", "48000", "-c:a", "pcm_s24le", str(dst)])
            files["loop"] = dst
        else:
            cut(raw, "song", 0, probe(raw)["duration_s"])
        bloom_s = mel["bloom_bars"] * bar_s
        cut(lead, "leadin", 0, bloom_s + bar_s, ",afade=t=in:d=%.3f:curve=qsin,afade=t=out:st=%.3f:d=%.3f" % (bloom_s, bloom_s, bar_s))
        hand = {"format": "played-melody-handoff", "version": 1, "bpm": mel["bpm"], "meter": [mel["meter"], 4], "from": "the end of the last played note's bar",
                "bloom_at_s": 0.0, "leadin_at_s": 0.0, "music_at_s": round(bloom_s, 4), "loop_s": round(secs, 4) if loops else None,
                "bleed_s": mel["bleed_s"], "section_s": round(piece["section_bars"] * bar_s, 4), "files": {k: v.name for k, v in files.items()}}
        sfx = {k: home / v for k, v in mel["files"].items() if k in ("trigger", "bloom")} if home else {}
        gone = [str(v) for v in sfx.values() if not v.exists()]
        if gone:
            res["warnings"].append("not found, so no demo: " + ", ".join(gone))
        elif len(sfx) == 2:  # the whole moment in one file, to listen to
            demo = out_file(folder / (name + "_demo.wav"))
            places = [(sfx["trigger"], 0.0), (sfx["bloom"], music_at - bloom_s), (files["leadin"], music_at - bloom_s), (files["enter" if loops else "song"], music_at)]
            if loops:
                places.append((files["loop"], music_at + secs))
            stop = music_at + (secs + min(secs, 2 * piece["section_bars"] * bar_s) if loops else probe(files["song"])["duration_s"])
            graph, args = [], []
            for i, (f, at) in enumerate(places):
                args += ["-i", str(f)]
                db = a.lufs + a.sfx_over - (measure_file(f)["lufs_i"] or a.lufs) if i < 2 else 0.0
                graph.append("[%d:a]aresample=48000,aformat=channel_layouts=stereo,volume=%.3fdB,adelay=%dS:all=1[p%d]" % (i, db, round(at * 48000), i))
            graph.append("".join("[p%d]" % i for i in range(len(places))) + "amix=inputs=%d:duration=longest:normalize=0,atrim=end=%.4f,afade=t=out:st=%.4f:d=3"
                         % (len(places), stop, stop - 3))
            loud = tmpd / "demo.wav"
            ffmpeg(["-y"] + args + ["-filter_complex", ";".join(graph), "-ar", "48000", "-c:a", "pcm_f32le", str(loud)])
            over = max(0.0, (measure_file(loud)["true_peak_dbtp"] or -99) + 1.0)
            ffmpeg(["-y", "-i", str(loud), "-af", "volume=%.3fdB" % -over, "-c:a", "pcm_s24le", str(demo)])
            files["demo"] = demo
        js = out_file(folder / (name + ".handoff.json"))
        write_lf(js, json.dumps(hand, indent=1) + "\n")
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    res.update({"files": {k: str(v.resolve()) for k, v in files.items()}, "handoff": str(js.resolve()), "music_at_s": hand["music_at_s"], "loop_s": hand["loop_s"],
                "next": "listen to the demo; the score is a sketch to edit, or to hand to mw.py gen --task cover for a performed sound"})
    return res


def main_result(argv):
    """Run another mw.py command in this process and hand back its result."""
    a = build_parser().parse_args(argv)
    return a.fn(a)


def cmd_notate(a):
    score, kind = load_score(a, a.score)
    dst = out_file(a.out, a.score)
    to = a.to or {".abc": "abc", ".mid": "midi", ".midi": "midi", ".musicxml": "musicxml", ".xml": "musicxml",
                  ".txt": "tab", ".tab": "tab"}.get(dst.suffix.lower())
    if not to:
        raise MwError("say the format with --to abc|musicxml|midi|tab, or end --out in .abc, .musicxml, .mid or .txt")
    warn = list(score.warnings)
    if to == "midi":
        notation.write_midi(score, dst)
    elif to == "abc":
        write_lf(dst, notation.write_abc(score, a.grid))
    elif to == "musicxml":
        write_lf(dst, notation.write_musicxml(score, a.grid))
    else:
        text, w = notation.write_tab(score, notation.tuning_from_spec(a.tuning), a.grid, max_fret=a.max_fret)
        write_lf(dst, text + "\n")
        warn += w
    if to in ("abc", "musicxml", "tab") and kind in ("midi", "tab"):
        warn.append(f"notes were snapped to a grid of {a.grid} steps a beat; triplets and free rhythm come out approximate")
    return {"ok": True, "from": kind, "to": to, "out": str(dst.resolve()), **score.summary(), "warnings": warn,
            "next": "open .musicxml in MuseScore (free) for a printable score; mw.py render plays any of these back"}


def split_at_onsets(notes, onsets, min_note=0.06):
    out = []
    for n in notes:
        cuts = [t for t in onsets if n.start + min_note < t < n.end() - min_note]
        s = n.start
        for c in cuts + [n.end()]:
            out.append(notation.Note(s, c - s, n.pitch, n.vel))
            s = c
    return out


def gate_notes(score, src, below_db, lowest, highest):
    """Drop notes the recording barely sounds (hiss and hum in rests read as notes) or that fall outside the range."""
    tmpd = Path(tempfile.mkdtemp(prefix="mw_gate_"))
    try:
        env = envelope_db(src, tmpd)
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    ref = sorted(env)[int(0.95 * (len(env) - 1))] if env else 0.0
    thr = ref - below_db
    lo, hi = notation.parse_pitch_name(lowest), notation.parse_pitch_name(highest)
    dropped = {"quiet": 0, "range": 0}
    for tr in score.tracks:
        keep = []
        for n in tr.notes:
            if not lo <= n.pitch <= hi:
                dropped["range"] += 1
                continue
            i0 = int(score.seconds(n.start) / ENV_HOP)
            i1 = max(int(score.seconds(n.end()) / ENV_HOP), i0 + 1)
            seg = env[i0:i1] or [-120.0]
            level = 10 * math.log10(sum(10 ** (v / 10) for v in seg) / len(seg))
            if level < thr:
                dropped["quiet"] += 1
                continue
            keep.append(n)
        tr.notes = keep
    return {"threshold_db": round(thr, 1), "dropped_quiet": dropped["quiet"], "dropped_out_of_range": dropped["range"]}


def cmd_transcribe(a):
    src = need_file(a.audio)
    dst = out_file(a.out)
    if dst.suffix.lower() not in (".mid", ".midi"):
        raise MwError("--out is the MIDI file (.mid); add --to abc,musicxml,tab for notation beside it")
    prog = notation.program_of(a.program) if a.program is not None else None
    res = {"ok": True, "audio": str(src.resolve()), "engine": a.engine}
    if a.engine == "basic-pitch":
        exe = os.environ.get("MUSICWRIGHT_BASIC_PITCH") or shutil.which("basic-pitch")
        if not exe:
            return {"ok": False, "error": "basic-pitch is not installed",
                    "fix": 'uv tool install --python 3.11 basic-pitch --with "numpy<2" --with "setuptools<81"   '
                           "(Apache-2.0, a few hundred MB with TensorFlow; it does not install on Python 3.12+)"}
        tmpd = Path(tempfile.mkdtemp(prefix="mw_bp_"))
        try:
            os.environ.setdefault("PYTHONIOENCODING", "utf-8")  # basic-pitch prints emoji; a Windows console codec would crash it
            run([exe, str(tmpd), str(src)])
            mids = list(tmpd.glob("*.mid"))
            if not mids:
                raise MwError("basic-pitch wrote no MIDI file")
            score = notation.parse_midi(mids[0].read_bytes())
        finally:
            shutil.rmtree(tmpd, ignore_errors=True)
        bp_bpm = score.tempos[0][1]
        bpm = a.bpm or bp_bpm
        if a.bpm and abs(a.bpm - bp_bpm) > 1e-6:  # basic-pitch writes its own tempo; rescale beats to the asked one
            k = a.bpm / bp_bpm
            for n in score.notes():
                n.start *= k
                n.dur *= k
            score.tempos = [(0.0, float(a.bpm))]
        for t in score.tracks:
            if prog is not None:
                t.program = prog
    else:
        try:
            import librosa
            import numpy as np  # noqa: F401
        except ImportError:
            script = Path(__file__).resolve()
            args = " ".join(f'"{x}"' for x in [a.audio, "--out", a.out] + (["--to", a.to] if a.to else []) + (["--bpm", str(a.bpm)] if a.bpm else []))
            return {"ok": False, "error": "librosa is not installed in this Python (transcribe uses its pyin pitch tracker)",
                    "fix": f'uv run --no-project --python 3.12 --with librosa --with soundfile python "{script}" transcribe {args}'}
        y, sr = librosa.load(str(src), sr=22050, mono=True)
        hop = 256
        fmin = librosa.note_to_hz(a.lowest)
        fmax = librosa.note_to_hz(a.highest)
        f0, voiced, _ = librosa.pyin(y, fmin=fmin, fmax=fmax, sr=sr, frame_length=2048, hop_length=hop)
        rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0]
        times = librosa.times_like(f0, sr=sr, hop_length=hop)
        f0l = [None if (v != v) else float(v) for v in f0]
        notes = notation.notes_from_f0([float(t) for t in times], f0l, [bool(v) for v in voiced],
                                       [float(r) for r in rms], hop=hop / sr)
        onsets = [float(t) for t in librosa.onset.onset_detect(y=y, sr=sr, hop_length=hop, units="time", backtrack=False)]
        notes = split_at_onsets(notes, onsets)
        bpm = a.bpm
        if not bpm:
            tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
            bpm = round(float(np.atleast_1d(tempo)[0]), 1) or 120.0
            res["bpm_estimated"] = True
        score = notation.score_from_seconds(notes, bpm, 73 if prog is None else prog, src.stem)
        if not score.notes():
            raise MwError("no pitched notes found; is the audio silent, or outside --lowest/--highest?")
        score.title = src.stem
    res["gate"] = gate_notes(score, src, a.gate, a.lowest, a.highest)
    if not score.notes():
        raise MwError("every note fell under the level gate or outside --lowest/--highest; lower --gate or widen the range")
    score.meter = tuple(int(x) for x in a.meter.split("/")) if a.meter else score.meter
    score.key = score.key or notation.estimate_key(score.notes())
    notation.write_midi(score, dst)
    files = {"midi": str(dst.resolve())}
    warn = []
    for fmt in [f.strip() for f in (a.to or "").split(",") if f.strip()]:
        ext = {"abc": ".abc", "musicxml": ".musicxml", "tab": ".tab.txt"}.get(fmt)
        if not ext:
            raise MwError(f"--to {fmt}: choose from abc, musicxml, tab")
        f = dst.with_name(dst.stem + ext)
        if fmt == "abc":
            write_lf(f, notation.write_abc(score, a.grid))
        elif fmt == "musicxml":
            write_lf(f, notation.write_musicxml(score, a.grid))
        else:
            text, w = notation.write_tab(score, notation.tuning_from_spec(a.tuning), a.grid)
            write_lf(f, text + "\n")
            warn += w
        files[fmt] = str(f.resolve())
    if a.engine == "pyin":
        warn.append("pyin follows one line: chords come back as one note, and a free-time take is notated against "
                    f"{bpm:g} bpm, so the rhythm is approximate (check mw.py pulse; pass --bpm when you know it)")
    res.update({"files": files, **score.summary(), "warnings": warn,
                "next": "mw.py render the MIDI and compare it with the recording by ear; open the .musicxml in MuseScore to read or fix it"})
    return res


# ---------------------------------------------------------------- projects, ledger, studio

BRIEF = """# {name}

- Use: {use} (game-loop, game-cue, film-cue, listening, song)
- Length: {duration} s
- Destination loudness preset: {preset}
- Mood and story arc:
- Instruments (and ones to keep out):
- Tempo feel and key (or leave to the model):
- References described in words (never upload or name a living artist):
- Must hit (times in seconds, for film cues):

## Decisions
"""


def cmd_new(a):
    d = Path(a.dir)
    if (d / "music.json").exists():
        raise MwError(f"{d} already has music.json")
    if a.preset and a.preset not in presets():
        raise MwError(f"unknown preset {a.preset}; choose from {', '.join(sorted(presets()))}")
    for sub in ("takes", "out", "sheets"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    pr = a.preset or {"game-loop": "game-music", "game-cue": "game-music", "film-cue": "web-video",
                      "listening": "streaming", "song": "streaming"}[a.use]
    man = {"musicwright": VERSION, "name": a.name, "use": a.use, "duration_s": a.duration, "loudness_preset": pr,
           "created": now(), "ai_generated": True, "deliverables": [], "disclosure": None}
    write_lf(d / "music.json", json.dumps(man, indent=1) + "\n")
    if not (d / "brief.md").exists():
        write_lf(d / "brief.md", BRIEF.format(name=a.name, use=a.use, duration=a.duration, preset=pr))
    (d / "ledger.jsonl").touch()
    return {"ok": True, "dir": str(d.resolve()), "manifest": man, "next": "fill brief.md, then mw.py gen ... --out " + str(d / "takes")}


def find_ledger(path):
    p = Path(path).resolve()
    for cand in [p] + list(p.parents):
        if (cand / "ledger.jsonl").exists():
            return cand / "ledger.jsonl"
        if cand.is_dir() and (cand / "music.json").exists():
            return cand / "ledger.jsonl"
    return None


def cmd_verdict(a):
    target = Path(a.take)
    led = find_ledger(target.parent if target.suffix else target) or (target.parent / "ledger.jsonl")
    rows = read_jsonl(led)
    match = next((r for r in reversed(rows) if r.get("type") == "take" and (r.get("file") == str(target.resolve()) or Path(r.get("file", "")).name == target.name or r.get("take") in (a.take, target.stem))), None)
    if not match and not target.is_file():
        raise MwError(f"no such file and no logged take named {a.take}")
    v = {"type": "verdict", "date": now(), "take": match.get("take") if match else target.stem,
         "file": match.get("file") if match else str(target), "verdict": a.verdict, "note": a.note or "",
         "by": a.by}
    append_jsonl(led, v)
    st = dict(v)
    if match:
        st["recipe"] = {k: match.get(k) for k in ("route", "model", "seed", "caption", "lyrics", "params", "duration_s")}
    append_jsonl(studio_dir() / "verdicts.jsonl", st)
    return {"ok": True, "ledger": str(led), "studio": str(studio_dir() / "verdicts.jsonl"), "recorded": v,
            "matched_take": bool(match)}


def cmd_ledger(a):
    led = find_ledger(a.dir)
    if not led:
        raise MwError(f"no ledger.jsonl at or above {a.dir}")
    rows = read_jsonl(led)
    takes = [r for r in rows if r.get("type") == "take"]
    verdicts = {}
    for r in rows:
        if r.get("type") == "verdict":
            verdicts.setdefault(r.get("take"), []).append({"verdict": r["verdict"], "note": r.get("note"), "date": r.get("date")})
    for t in takes:
        t["verdicts"] = verdicts.get(t.get("take"), [])
    return {"ok": True, "ledger": str(led), "takes": takes, "unjudged": [t["take"] for t in takes if not t["verdicts"]]}


AGENT_BY = ("agent", "model", "rule")


def _slot_status(name, slot, latest):
    cands = list(slot.get("candidates") or [])
    keeps = [c for c in cands if latest.get(c, {}).get("verdict") == "keep"
             and not str(latest[c].get("by") or "").lower().startswith(AGENT_BY)]
    row = {"slot": name, "candidates": cands, "default": slot.get("default"),
           "verdicts": {c: latest[c]["verdict"] for c in cands if c in latest}}
    if not cands:
        row["status"] = "no candidates"
    elif len(keeps) == 1:
        row.update(status="picked", pick=keeps[0])
    elif len(keeps) > 1:
        row.update(status="several keeps", keeps=keeps)
    else:
        row["status"] = "waiting for ears"
    return row


def cmd_slots(a):
    d = Path(a.dir).resolve()
    sf = d / "slots.json"
    if not sf.is_file():
        raise MwError(f"no slots.json in {d}: write {{\"slots\": {{\"<slot>\": {{\"candidates\": [\"<take>\", ...], \"default\": \"<take>\"}}}}}}")
    slots = json.loads(sf.read_text(encoding="utf-8")).get("slots") or {}
    led = find_ledger(d)
    rows = read_jsonl(led) if led and led.exists() else []
    files = {r.get("take"): r.get("file") for r in rows if r.get("type") == "take"}
    latest = {}
    for r in rows:
        if r.get("type") == "verdict":
            latest[r.get("take")] = r
    table = [_slot_status(n, s, latest) for n, s in slots.items()]
    shipped = []
    if a.ship:
        od = d / "out"
        od.mkdir(exist_ok=True)
        for row in table:
            if row["status"] != "picked":
                continue
            src = Path(files.get(row["pick"]) or "")
            if not src.is_file():
                row["status"] = "pick has no file"
                continue
            dst = od / f"{slug(row['slot'])}{src.suffix}"
            shutil.copyfile(src, dst)
            shipped.append({"slot": row["slot"], "take": row["pick"], "file": str(dst)})
    waiting = [r["slot"] for r in table if r["status"] != "picked"]
    return {"ok": not (a.ship and waiting), "slots": table, "picked": len(table) - len(waiting),
            "waiting": waiting, "shipped": shipped,
            "reading": "a slot ships only a candidate a person kept (a keep --by agent/model/rule is a default, not a pick); "
                       "the default is what to play first, never what ships"}


NOTE_FILES = {"taste": "taste.md", "lesson": "lessons.md", "recipe": "recipes.md", "idea": "ideas.md"}


def cmd_note(a):
    sd = studio_dir()
    sd.mkdir(parents=True, exist_ok=True)
    f = sd / NOTE_FILES[a.kind]
    if not f.exists():
        write_lf(f, f"# {a.kind.capitalize()} notes\n\nAppended by mw.py note; curate with musicwright-curate.\n\n")
    with open(f, "a", encoding="utf-8", newline="\n") as fh:
        src = f" (source: {a.source})" if a.source else ""
        fh.write(f"- {_dt.date.today().isoformat()}: {a.text}{src}\n")
    return {"ok": True, "file": str(f), "kind": a.kind}


# ---------------------------------------------------------------- generation

def recipes():
    return load_json(REFS / "recipes.json")["recipes"]


def sections_to_lyrics(sections):
    if not sections:
        return None
    return "\n\n".join(f"[{s.strip()}]" for s in sections.split("|") if s.strip())


def graph_acestep(r, caption, lyrics, seed, duration, bpm, key, prefix, overrides):
    p = dict(r["params"])
    p.update(overrides)
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": p["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "DualCLIPLoader", "inputs": {"clip_name1": p["clip1"], "clip_name2": p["clip2"], "type": "ace", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": p["vae"]}},
        "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"shift": p["shift"], "model": ["1", 0]}},
        "5": {"class_type": "TextEncodeAceStepAudio1.5", "inputs": {
            "clip": ["2", 0], "tags": caption, "lyrics": lyrics or "[Instrumental]", "seed": seed,
            "bpm": bpm or p.get("bpm", 90), "duration": float(duration), "timesignature": str(p.get("timesignature", "4")),
            "language": p.get("language", "en"), "keyscale": key or p.get("keyscale", "C major"),
            "generate_audio_codes": True, "cfg_scale": p["lm_cfg"], "temperature": p["temperature"],
            "top_p": p["top_p"], "top_k": 0, "min_p": 0.0}},
        "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
        "7": {"class_type": "EmptyAceStep1.5LatentAudio", "inputs": {"seconds": float(duration), "batch_size": 1}},
        "8": {"class_type": "KSampler", "inputs": {
            "model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0], "seed": seed,
            "steps": p["steps"], "cfg": p["cfg"], "sampler_name": p["sampler"], "scheduler": p["scheduler"], "denoise": 1.0}},
        "9": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
        "10": {"class_type": "SaveAudio", "inputs": {"audio": ["9", 0], "filename_prefix": prefix}},
    }, p


def graph_minimax3(r, caption, lyrics, seed, duration, bpm, key, prefix, overrides):
    p = dict(r["params"])
    p.update(overrides)
    return {
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": p["text_encoder"], "type": "minimax", "device": "default"}},
        "6": {"class_type": "UNETLoader", "inputs": {"unet_name": p["unet"], "weight_dtype": "default"}},
        "7": {"class_type": "VAELoader", "inputs": {"vae_name": p["vae"]}},
        "13": {"class_type": "MiniMaxMusic3TextEncode", "inputs": {
            "clip": ["3", 0], "caption": caption, "lyrics": lyrics or "[instrumental]", "seed": seed,
            "max_duration": min(float(duration) * p.get("duration_pad", 1.2), p.get("max_seconds", 340.0)),
            "cfg_scale": p["lm_cfg"], "top_k": p["top_k"]}},
        "15": {"class_type": "EmptyMiniMaxMusic3LatentAudio", "inputs": {"seconds": ["13", 1], "batch_size": 1}},
        "10": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["13", 0]}},
        "9": {"class_type": "KSampler", "inputs": {
            "model": ["6", 0], "seed": seed, "steps": p["steps"], "cfg": p["cfg"], "sampler_name": p["sampler"],
            "scheduler": p["scheduler"], "positive": ["13", 0], "negative": ["10", 0], "latent_image": ["15", 0], "denoise": 1.0}},
        "42": {"class_type": "VAEDecodeAudioTiled", "inputs": {"samples": ["9", 0], "vae": ["7", 0], "tile_size": 1536, "overlap": 64}},
        "35": {"class_type": "SaveAudio", "inputs": {"audio": ["42", 0], "filename_prefix": prefix}},
    }, p


def graph_stableaudio3(r, caption, lyrics, seed, duration, bpm, key, prefix, overrides):
    p = dict(r["params"])
    p.update(overrides)
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": p["checkpoint"]}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": p["clip"], "type": "stable_audio", "device": "default"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": caption}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": ""}},
        "5": {"class_type": "EmptyLatentAudio", "inputs": {"seconds": float(duration), "batch_size": 1}},
        "6": {"class_type": "KSampler", "inputs": {
            "model": ["1", 0], "seed": seed, "steps": p["steps"], "cfg": p["cfg"], "sampler_name": p["sampler"],
            "scheduler": p["scheduler"], "positive": ["3", 0], "negative": ["4", 0], "latent_image": ["5", 0], "denoise": 1.0}},
        "7": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["6", 0], "vae": ["1", 2]}},
        "8": {"class_type": "SaveAudio", "inputs": {"audio": ["7", 0], "filename_prefix": prefix}},
    }, p


def graph_yue2(r, caption, lyrics, seed, duration, bpm, key, prefix, overrides):
    """YuE2 plans an ABC score from style and lyrics, then renders it; PreviewAny returns the score."""
    p = dict(r["params"])
    p.update(overrides)
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": p["checkpoint"]}},
        "2": {"class_type": "YuE2GenerateABC", "inputs": {
            "clip": ["1", 1], "style": caption, "lyrics": lyrics, "seed": seed, "mode": "full", "max_abc_tokens": p["max_abc_tokens"],
            "temperature": p["abc_temperature"], "top_p": p["abc_top_p"], "top_k": p["abc_top_k"],
            "repetition_penalty": p["abc_repetition_penalty"], "penalty_window": p["abc_penalty_window"]}},
        "3": {"class_type": "YuE2GenerateMusic", "inputs": {
            "clip": ["1", 1], "style": caption, "lyrics": lyrics, "abc": ["2", 0], "seed": seed, "mode": "full",
            "max_duration": float(duration), "temperature": p["music_temperature"], "top_p": p["music_top_p"],
            "top_k": p["music_top_k"], "repetition_penalty": p["music_repetition_penalty"]}},
        "4": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["3", 0]}},
        "5": {"class_type": "EmptyYuE2LatentAudio", "inputs": {"seconds": ["3", 1], "batch_size": 1}},
        "6": {"class_type": "KSampler", "inputs": {
            "model": ["1", 0], "seed": seed, "steps": p["steps"], "cfg": p["cfg"], "sampler_name": p["sampler"],
            "scheduler": p["scheduler"], "positive": ["3", 0], "negative": ["4", 0], "latent_image": ["5", 0], "denoise": 1.0}},
        "7": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["6", 0], "vae": ["1", 2]}},
        "8": {"class_type": "SaveAudio", "inputs": {"audio": ["7", 0], "filename_prefix": prefix}},
        "9": {"class_type": "PreviewAny", "inputs": {"source": ["2", 0]}},
    }, p


def graph_acestep_sft_pack(r, caption, lyrics, seed, duration, bpm, key, prefix, overrides):
    """ACE-Step through the ComfyUI-AceStep_SFT custom nodes (APG guidance, the pack's own samplers)."""
    p = dict(r["params"])
    p.update(overrides)
    return {
        "1": {"class_type": "AceStepSFTModelLoader", "inputs": {
            "diffusion_model": p["unet"], "text_encoder_1": p["clip1"], "text_encoder_2": p["clip2"], "vae_name": p["vae"]}},
        "2": {"class_type": "AceStepSFTTextEncode", "inputs": {
            "clip": ["1", 1], "caption": caption, "lyrics": lyrics or "[Instrumental]", "instrumental": not lyrics, "seed": seed,
            "duration": float(duration), "bpm": bpm or p.get("bpm", 90), "timesignature": str(p.get("timesignature", "4")),
            "language": p.get("language", "en"), "keyscale": key or p.get("keyscale", "C major")}},
        "3": {"class_type": "AceStepSFTGenerate", "inputs": {
            "model": ["1", 0], "positive": ["2", 0], "negative": ["2", 1], "vae": ["1", 2], "seed": seed,
            "steps": p["steps"], "cfg": p["cfg"], "sampler_name": p["sampler"], "scheduler": p["scheduler"], "denoise": 1.0,
            "duration": float(duration), "infer_method": p["infer_method"], "guidance_mode": p["guidance_mode"], "shift": p["shift"]}},
        "4": {"class_type": "AceStepSFTSaveAudio", "inputs": {"audio": ["3", 5], "filename_prefix": prefix, "format": "flac"}},
    }, p


GRAPHS = {"acestep15": graph_acestep, "acestep-sft-pack": graph_acestep_sft_pack, "minimax3": graph_minimax3, "stableaudio3": graph_stableaudio3, "yue2": graph_yue2}
ACE_GRAPHS = ("acestep15", "acestep-sft-pack")
COMFY_TASKS = ("cover", "repaint", "extract")


SA3_SHIFT = 2.0  # ComfyUI's timestep shift for Stable Audio 3
SA3_FRAME = 4096  # samples of one latent frame, at 44.1 kHz


def sa3_from_source(g, audio, a):
    """Stable Audio 3 started from the source: it is noised to 1 - strength and denoised with other seeds.

    harvestwright: stable-audio-uses-14 https://artintech.substack.com/p/14-unconventional-uses-of-stable blog - 2026-12-23
    KSampler's denoise is cut from a schedule of int(steps / denoise) steps, so at 8 steps 0.89 and up is pure noise and
    the source is ignored without a word: the noise levels go to the sampler as sigmas instead. The encoder takes stereo
    only, and cuts a length that is not whole frames (4,096 samples) at both ends, so every take would start up to 46 ms
    early. The first trim ends the source where the take ends, so that nothing after it fills the last frame (the gain was not
    read from it). AudioConcat turns mono into stereo and adds silence, the second trim leaves whole frames (and 8 samples, so
    that rounding never falls short of one), and the third gives the take the source's length back, which a loop needs.
    A quiet source is lost in the noise: check_task sets `src_gain`, which raises it here and lowers the take again.
    """
    k, level = g["6"]["inputs"], 1.0 - a.strength
    t = level / (SA3_SHIFT - (SA3_SHIFT - 1) * level)  # the model's own spacing, from this level down
    ts = [t * (k["steps"] - i) / k["steps"] for i in range(k["steps"] + 1)]
    sigmas = ", ".join(f"{SA3_SHIFT * v / (1 + (SA3_SHIFT - 1) * v):.5f}" for v in ts)
    g["9"] = {"class_type": "LoadAudio", "inputs": {"audio": audio}}
    g["10"] = {"class_type": "EmptyAudio", "inputs": {"duration": 0.2, "sample_rate": 44100, "channels": 2}}
    g["18"] = {"class_type": "TrimAudioDuration", "inputs": {"audio": ["9", 0], "start_index": 0.0, "duration": float(a.duration)}}
    g["11"] = {"class_type": "AudioConcat", "inputs": {"audio1": ["18", 0], "audio2": ["10", 0], "direction": "after"}}
    if a.src_gain:
        g["16"] = {"class_type": "AudioAdjustVolume", "inputs": {"audio": ["9", 0], "volume": a.src_gain}}
        g["17"] = {"class_type": "AudioAdjustVolume", "inputs": {"audio": ["7", 0], "volume": -a.src_gain}}
        g["18"]["inputs"]["audio"] = ["16", 0]
    frames = math.ceil(round(a.duration * 44100) / SA3_FRAME)
    g["15"] = {"class_type": "TrimAudioDuration", "inputs": {
        "audio": ["11", 0], "start_index": 0.0, "duration": round((frames * SA3_FRAME + 8) / 44100, 6)}}
    g["5"] = {"class_type": "VAEEncodeAudio", "inputs": {"audio": ["15", 0], "vae": ["1", 2]}}
    g["12"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": k["sampler_name"]}}
    g["13"] = {"class_type": "ManualSigmas", "inputs": {"sigmas": sigmas}}
    g["6"] = {"class_type": "SamplerCustom", "inputs": {
        "model": k["model"], "add_noise": True, "noise_seed": k["seed"], "cfg": k["cfg"], "positive": k["positive"],
        "negative": k["negative"], "sampler": ["12", 0], "sigmas": ["13", 0], "latent_image": ["5", 0]}}
    g["14"] = {"class_type": "TrimAudioDuration", "inputs": {
        "audio": ["17" if a.src_gain else "7", 0], "start_index": 0.0, "duration": float(a.duration)}}
    g["8"]["inputs"]["audio"] = ["14", 0]
    return g


def source_graph(g, task, audio, a):
    """Turn an ACE-Step text2music graph into cover or repaint of an uploaded source (log 2026-11-02).

    Cover with --strength: the source latent replaces the empty one and KSampler runs at denoise 1 - strength.
    Repaint: AudioLatentRepaintMask (comfy_nodes/) marks the window; KSampler keeps the rest.
    Cover otherwise (a listener preferred it blind, 2026-11-03): MWAceStep15CoverGuider feeds the source's semantic hints (is_covers=1), as the
    REST server does with audio codes; denoise 1, so --strength does not apply.
    Extract: the vendored MW extract nodes (comfy_nodes/musicwright_nodes/acestep15, research 06)
    put the "Extract the TRACK track" instruction in the text encoder and the source in a guider.
    """
    if "melody_encoder" in a.recipe_params:  # YuE2: SheetSage2 transcribes the source's melody; the template's melody mode sings over it
        g["10"] = {"class_type": "AudioEncoderLoader", "inputs": {"audio_encoder_name": a.recipe_params["melody_encoder"]}}
        g["11"] = {"class_type": "LoadAudio", "inputs": {"audio": audio}}
        g["2"] = {"class_type": "SheetSage2AudioToABC", "inputs": {"audio_encoder": ["10", 0], "audio": ["11", 0], "mode": "melody"}}
        g["3"]["inputs"]["mode"] = "melody"
        return g
    g["5"]["inputs"]["generate_audio_codes"] = False
    g["11"] = {"class_type": "LoadAudio", "inputs": {"audio": audio}}
    if task == "extract" or (task == "cover" and getattr(a, "hints", False)):
        t, k = g["5"]["inputs"], g["8"]["inputs"]
        g["12"] = {"class_type": "VAEEncodeAudio", "inputs": {"audio": ["11", 0], "vae": ["3", 0]}}
        g["5"] = {"class_type": "MWAceStep15TaskTextEncode", "inputs": {
            "clip": t["clip"], "text": t["tags"] or "", "task_type": task, "track_name": a.track or "None",
            "lyrics": t.get("lyrics", "") if task == "cover" else "",
            "bpm": t["bpm"], "duration": t["duration"], "keyscale": t["keyscale"],
            "timesignature": t["timesignature"], "language": t["language"], "seed": t["seed"]}}
        if task == "extract":
            g["13"] = {"class_type": "MWAceStep15ExtractGuider", "inputs": {
                "model": k["model"], "positive": ["5", 0], "negative": ["6", 0], "cfg": k["cfg"],
                "source_latents": ["12", 0], "track_name": a.track}}
        else:  # semantic-hint cover: the source's decoded 5 Hz codes steer, its latent is the start
            g["13"] = {"class_type": "MWAceStep15CoverGuider", "inputs": {
                "model": k["model"], "positive": ["5", 0], "negative": ["6", 0], "cfg": k["cfg"],
                "source_latents": ["12", 0]}}
        g["14"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": k["sampler_name"]}}
        g["15"] = {"class_type": "BasicScheduler", "inputs": {
            "model": k["model"], "scheduler": k["scheduler"], "steps": k["steps"], "denoise": 1.0}}
        g["16"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": k["seed"]}}
        g["8"] = {"class_type": "SamplerCustomAdvanced", "inputs": {
            "noise": ["16", 0], "guider": ["13", 0], "sampler": ["14", 0], "sigmas": ["15", 0], "latent_image": ["12", 0]}}
        del g["7"]
    elif task == "cover":
        g["7"] = {"class_type": "VAEEncodeAudio", "inputs": {"audio": ["11", 0], "vae": ["3", 0]}}
        g["8"]["inputs"]["denoise"] = round(1.0 - a.strength, 3)
    else:
        g["12"] = {"class_type": "VAEEncodeAudio", "inputs": {"audio": ["11", 0], "vae": ["3", 0]}}
        end = a.duration if a.end is None or a.end < 0 else a.end
        g["7"] = {"class_type": "AudioLatentRepaintMask", "inputs": {
            "samples": ["12", 0], "start_s": float(a.start or 0.0), "end_s": float(end), "fade_s": 0.0, "frames_per_s": 25.0}}
    return g


def upload_source(host, src):
    """Put the source in ComfyUI's input/musicwright folder; returns the LoadAudio name."""
    return cq.upload(host, Path(src).name, Path(src).read_bytes(), folder="musicwright")


def need_repaint_node(host, node="AudioLatentRepaintMask"):
    try:
        http(host + "/object_info/" + node, timeout=10)[node]
    except (urllib.error.URLError, OSError, ValueError, KeyError):
        raise MwError(f"{host} has no {node} node; copy {NODES} into ComfyUI's custom_nodes folder "
                      "and restart ComfyUI, or use --recipe acestep-rest")


def need_pack_node(host, node, pack):
    """A recipe that runs on a third-party node pack says so before it queues anything."""
    try:
        http(host + "/object_info/" + node, timeout=10)[node]
    except (urllib.error.URLError, OSError, ValueError, KeyError):
        raise MwError(f"{host} has no {node} node; this recipe needs {pack} (optional, installing it is your call), "
                      "or use --recipe acestep-xl-sft")


def pick_comfy(hosts, needed_model):
    """First reachable host that has the model; returns (host, info) or raises."""
    tried = []
    for h in hosts:
        try:
            models = http(h + "/models/diffusion_models", timeout=5) + http(h + "/models/checkpoints", timeout=5)
        except (urllib.error.URLError, OSError, ValueError) as e:
            tried.append(f"{h}: unreachable ({type(e).__name__})")
            continue
        if needed_model in models:
            q = http(h + "/queue", timeout=5)
            return h, {"running": len(q.get("queue_running", [])), "pending": len(q.get("queue_pending", []))}
        tried.append(f"{h}: no {needed_model}")
    raise MwError("no ComfyUI host can run this recipe: " + "; ".join(tried))


def parse_loras(specs):
    """--lora NAME[:STRENGTH] -> [(name, strength)]; the strength defaults to 1.0."""
    out = []
    for spec in specs or []:
        name, _, st = spec.rpartition(":") if ":" in spec else (spec, "", "")
        if not name:
            name, st = st, ""
        try:
            out.append((name, float(st) if st else 1.0))
        except ValueError:
            raise MwError(f"--lora wants NAME or NAME:STRENGTH, got {spec}")
    return out


def add_loras(g, loras):
    """Chain LoraLoaderModelOnly nodes after the graph's model loader and rewire its MODEL users."""
    if not loras:
        return g
    src = next((k for k, n in g.items() if n["class_type"] in ("UNETLoader", "CheckpointLoaderSimple")), None)
    if src is None:
        raise MwError("--lora: this graph has no UNETLoader or CheckpointLoaderSimple to hang the LoRA on")
    prev, ids = [src, 0], []
    for i, (name, st) in enumerate(loras):
        nid = f"lora{i + 1}"
        g[nid] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": prev, "lora_name": name, "strength_model": st}}
        ids.append(nid)
        prev = [nid, 0]
    for k, n in g.items():
        if k in ids:
            continue
        for key, v in n["inputs"].items():
            if v == [src, 0]:
                n["inputs"][key] = prev
    return g


ST_BYTES = {"BOOL": 1, "U8": 1, "I8": 1, "F8_E4M3": 1, "F8_E5M2": 1, "I16": 2, "U16": 2, "F16": 2, "BF16": 2,
            "I32": 4, "U32": 4, "F32": 4, "I64": 8, "U64": 8, "F64": 8}


def st_header(path):
    """Read a .safetensors header (standard library only): (tensors, metadata, offset where the data starts)."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        n = int.from_bytes(f.read(8), "little")
        if size < 10 or n > min(size - 8, 100_000_000):
            raise MwError(f"{path} is not a .safetensors file, or it is cut short")
        h = json.loads(f.read(n))
    meta = h.pop("__metadata__", None) if isinstance(h, dict) else None
    if not isinstance(h, dict) or not all(isinstance(v, dict) and isinstance(v.get("shape"), list) for v in h.values()):
        raise MwError(f"{path}: the header is not a .safetensors tensor list")
    return h, meta if isinstance(meta, dict) else {}, 8 + n


def st_check_data(path, tensors, start):
    """Refuse a file that does not hold the bytes its header lists (a broken download, a header without data)."""
    end = 0
    for k, v in tensors.items():
        try:
            a, b = v["data_offsets"]
            fits = 0 <= a <= b and b - a == math.prod(v["shape"]) * ST_BYTES[v["dtype"]]
        except (KeyError, TypeError, ValueError):
            fits = False
        if not fits:
            raise MwError(f"{path}: the header entry for {k} is not valid, or its size does not match its shape")
        end = max(end, b)
    if os.path.getsize(path) != start + end:
        raise MwError(f"{path} holds {os.path.getsize(path) - start} bytes of weights, its header lists {end}: copy or download it again")


# The up and down matrix names ComfyUI's LoRA loader reads (harvestwright: sion971-ace-step-studio
# https://github.com/ACE-Music/ACE-Step-1.5/discussions/1371 tier - 2026-12-22)
LORA_PAIRS = (("lora_up.weight", "lora_down.weight"), ("lora_B.weight", "lora_A.weight"), ("lora_B.default.weight", "lora_A.default.weight"),
              ("lora.up.weight", "lora.down.weight"), ("lora_linear_layer.up.weight", "lora_linear_layer.down.weight"), ("lora_B", "lora_A"))
LORA_PARTS = [n for pair in LORA_PAIRS for n in pair] + ["lora_mid.weight"]
PEFT_PREFIX = "base_model.model."


def bare_module(stem):
    """The decoder layer a dotted adapter key names, whatever wrappers it was saved through."""
    while stem.startswith((PEFT_PREFIX, "diffusion_model.", "decoder.")):
        stem = stem[len(PEFT_PREFIX):] if stem.startswith(PEFT_PREFIX) else stem.partition(".")[2]
    return stem


def split_adapter_key(key):
    """layers.0.q_proj.lora_A.weight -> (layers.0.q_proj, lora_A.weight); lycoris_x.lokr_w2_a -> (lycoris_x, lokr_w2_a)."""
    part = next((n for n in LORA_PARTS if key.endswith("." + n)), key.rpartition(".")[2])
    return key[:-len(part) - 1], part


def adapter_delta(parts):
    """The weight change one layer's tensors describe: (its shape, the factors multiplied into it, what is broken).
    The shape is None for a kind this check cannot size. A factor is a tuple of tensor names; all zeros in one means no change."""
    def product(left, right):
        if left not in parts or right not in parts:
            raise MwError(f"{left if right in parts else right} is missing")
        lt, rt = parts[left]["shape"], parts[right]["shape"]
        if len(lt) < 2 or len(rt) < 2 or math.prod(lt[1:]) != rt[0] or not math.prod(lt + rt):
            raise MwError(f"{left} {lt} and {right} {rt} do not multiply")
        return (left, right), [lt[0], math.prod(rt[1:])]

    def factor(whole):
        if whole not in parts:
            return product(whole + "_a", whole + "_b")
        shp = parts[whole]["shape"]
        if len(shp) < 2 or not math.prod(shp):
            raise MwError(f"{whole} {shp} is not a matrix")
        return (whole,), [shp[0], math.prod(shp[1:])]

    kinds = [pair for pair in LORA_PAIRS if pair[0] in parts or pair[1] in parts]
    kinds += [k for k in ("lokr_", "hada_", "oft_blocks") if any(n.startswith(k) for n in parts)]
    kinds += [k for k in ("diff", "set_weight", "w_norm") if k in parts]
    if len(kinds) != 1:
        return None, [], "holds no weights ComfyUI reads" if not kinds else "has two kinds of adapter, and ComfyUI applies only one"
    kind = kinds[0]
    try:
        if kind == "oft_blocks" or {"lora_mid.weight", "reshape_weight", "lokr_t2", "hada_t1", "hada_t2"} & set(parts):
            return None, [], None
        if kind == "lokr_":
            (n1, a), (n2, b) = factor("lokr_w1"), factor("lokr_w2")
            return [a[0] * b[0], a[1] * b[1]], [n1, n2], None
        if kind == "hada_":
            (n1, a), (n2, b) = product("hada_w1_a", "hada_w1_b"), product("hada_w2_a", "hada_w2_b")
            return (a, [n1, n2], None) if a == b else (None, [], f"halves of different size, {a} and {b}")
        if isinstance(kind, tuple):
            names, shape = product(*kind)
            return shape, [names], None
        return parts[kind]["shape"], [] if kind == "set_weight" else [(kind,)], None
    except MwError as e:
        return None, [], str(e)


def st_all_zero(f, start, entry):
    a, b = entry["data_offsets"]
    f.seek(start + a)
    for left in range(b - a, 0, -(1 << 20)):
        chunk = f.read(min(left, 1 << 20))
        if chunk.count(0) != len(chunk):
            return False
    return True


def cmd_lora_check(a):
    """Check that a LoRA/LoKr/LoHa adapter's keys and shapes fit a ComfyUI diffusion model and that it holds weights,
    optionally copy it to loras/."""
    need_file(a.adapter)
    need_file(a.unet)
    ad, meta, start = st_header(a.adapter)
    st_check_data(a.adapter, ad, start)
    base = st_header(a.unet)[0]
    if not any(k.startswith("decoder.") for k in base):
        raise MwError("--unet does not look like an ACE-Step 1.5 diffusion model (no decoder.* keys)")
    mods = {}
    for k, v in ad.items():
        stem, part = split_adapter_key(k)
        mods.setdefault(stem, {})[part] = v
    lookup = {}
    for k in base:
        if k.startswith("decoder.") and k.endswith(".weight"):
            mod = k[len("decoder."):-len(".weight")]
            lookup["lycoris_" + mod.replace(".", "_")] = k
            lookup[PEFT_PREFIX + mod] = k
            lookup["diffusion_model.decoder." + mod] = k  # ai-toolkit
            lookup["lora_unet_decoder_" + mod.replace(".", "_")] = k
    matched, missing, bad, broken, zeros, unread, layers = 0, [], [], [], [], 0, {}
    with open(a.adapter, "rb") as f:
        for stem, parts in mods.items():
            target = lookup.get(stem)
            if target is None:
                missing.append(stem)
                continue
            want = base[target]["shape"]
            got, factors, problem = adapter_delta(parts)
            if problem:
                broken.append({"module": stem, "problem": problem})
                continue
            if got is None:
                unread += 1
            elif got not in (want, [want[0], math.prod(want[1:])]):
                bad.append({"module": stem, "adapter": got, "model": want})
                continue
            matched += 1
            if any(st_all_zero(f, start, parts[n]) for names in factors for n in names):
                zeros.append(stem)
            else:
                kind = re.sub(r"^layers\.\d+\.", "", target[len("decoder."):-len(".weight")])
                layers[kind] = layers.get(kind, 0) + 1
    rep = {"ok": bool(matched) and not missing and not bad and not broken, "adapter": str(Path(a.adapter).resolve()), "unet": str(Path(a.unet).resolve()),
           "format": meta.get("format"), "algo": meta.get("algo"), "modules": len(mods), "matched": matched,
           "missing": missing[:10], "missing_count": len(missing), "shape_mismatch": bad[:5], "shape_mismatch_count": len(bad),
           "broken": broken[:5], "broken_count": len(broken),
           "shape_unchecked_count": unread, "zero_count": len(zeros), "zero": zeros[:5], "active_layers": layers}
    if zeros and not layers and not bad and not broken:
        rep["ok"] = False
        rep["hint"] = "every matched adapter holds only zeros, so it changes nothing: the training did not reach these layers"
    elif bad:
        rep["hint"] = "shapes differ: the adapter was trained on another ACE-Step 1.5 size (turbo/base 2B vs XL); load it on the DiT it was trained on"
    elif broken:
        rep["hint"] = "ComfyUI cannot apply these layers as they are (see broken): get the file again or export it again"
    elif any(PEFT_PREFIX + bare_module(m) in lookup for m in missing):
        rep["hint"] = (f"these layers exist, but ComfyUI does not know the key prefix and skips them: rename each key to "
                       f"{PEFT_PREFIX}<layer>, for example {PEFT_PREFIX}layers.0.self_attn.q_proj.lora_A.weight")
    elif missing:
        rep["hint"] = "keys ComfyUI will not map; it loads the rest and logs 'lora key not loaded' for these"
    elif not mods:
        rep["hint"] = "the file holds no tensors"
    if a.install and rep["ok"]:
        dst = Path(a.install) / (slug(a.name) + ".safetensors" if a.name else Path(a.adapter).name)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(a.adapter, dst)
        rep["installed"] = str(dst.resolve())
        rep["use"] = f"mw.py gen ... --lora {dst.name}:1.0, or a LoraLoaderModelOnly node after the UNETLoader"
    elif a.install:
        rep["installed"] = None
    return rep


def gen_comfy(a, r, seeds, caption, lyrics, outdir):
    hosts = comfy_hosts(a.host)
    if a.dry_run:
        host, q = hosts[0], None
    else:
        host, q = pick_comfy(hosts, r["params"].get("unet") or r["params"]["checkpoint"])
        if r.get("needs_node"):
            need_pack_node(host, r["needs_node"], r.get("needs_pack", "its custom node pack"))
    ov = json.loads(a.set) if a.set else {}
    for k in ("cfg", "steps", "sampler", "scheduler", "shift"):
        v = getattr(a, k, None)
        if v is not None:
            ov[k] = v
    if a.planner:
        ov["clip2"] = a.planner
    if a.language and r["graph"] in ACE_GRAPHS:
        ov["language"] = a.language
    jobs, recipe_used, audio = [], None, None
    if a.task:
        if a.dry_run:
            audio = "musicwright/" + Path(a.src).name
        else:
            if a.task == "repaint":
                need_repaint_node(host)
            elif a.task == "extract":
                need_repaint_node(host, "MWAceStep15ExtractGuider")
            elif a.task == "cover" and a.hints:
                need_repaint_node(host, "MWAceStep15CoverGuider")
            audio = upload_source(host, a.src)
    for s in seeds:
        prefix = f"musicwright/{slug(a.name)}_s{s}"
        g, recipe_used = GRAPHS[r["graph"]](r, caption, lyrics, s, a.duration, a.bpm, a.key, prefix, ov)
        g = add_loras(g, parse_loras(getattr(a, "lora", None)))
        if a.task:
            a.recipe_params = recipe_used if r.get("graph") == "yue2" else {}
            g = sa3_from_source(g, audio, a) if r.get("graph") == "stableaudio3" else source_graph(g, a.task, audio, a)
        if a.dry_run:
            jobs.append({"seed": s, "graph": g})
            continue
        jobs.append({"seed": s, "prompt_id": cq.post(host, g, "musicwright")})
    notes = {}
    if r["graph"] in ACE_GRAPHS:
        filled = [f"{k} {v}" for k, given, v in (("bpm", a.bpm, recipe_used.get("bpm", 90)),
                                                  ("key", a.key, recipe_used.get("keyscale", "C major"))) if not given]
        if filled:
            notes["filled_in"] = filled
            notes["filled_note"] = "the ACE-Step text encoder needs a tempo and a key, so the recipe's values were sent; pass --bpm and --key to choose them"
    else:
        ignored = [o for o in ("bpm", "key", "language") if getattr(a, o, None)]
        if ignored:
            notes["ignored"] = ignored
            notes["ignored_note"] = "this model has no tempo, key or language input; put tempo and key in the caption"
    if getattr(a, "src_gain", 0):
        notes["source_raised_db"] = a.src_gain
        notes["source_note"] = ("the model does not follow a quiet source, so it gets a raised copy; the takes are lowered by the same amount "
                                "and come back about as quiet as the source (mw.py master makes them louder)")
    if a.dry_run:
        return {"ok": True, "dry_run": True, "host": host, "jobs": jobs, "params": recipe_used, **notes}
    base = {"host": host, "queue_before": q, "jobs": jobs, "params": recipe_used, **notes}
    if a.no_wait:
        return {"ok": True, "queued": True, **base,
                "next": f"mw.py gen --collect {outdir.resolve()} downloads, measures and logs the takes that have finished; run it again for the rest"}
    t0 = time.time()
    takes, failed = [], []
    for j, (entry, error) in zip(jobs, cq.wait_each(host, [j["prompt_id"] for j in jobs], a.timeout)):
        try:
            if error:
                raise error
            takes += fetch_comfy_takes(host, entry, outdir, a.name, j["seed"], j["prompt_id"])
        except cq.QueueError as e:  # the other seeds may be fine
            failed.append({**j, "error": str(e)})
    if not takes:
        raise MwError("; ".join(f"seed {f['seed']}: {f['error']}" for f in failed))
    return {"ok": True, **base, "elapsed_s": round(time.time() - t0), "takes": takes, **({"failed": failed} if failed else {})}


def take_file(outdir, name, seed, ext):
    """<name>_s<seed>.ext, or the same with _2, _3 when it exists: a take somebody may have judged is never overwritten."""
    dst, n = outdir / f"{slug(name)}_s{seed}{ext}", 1
    while dst.exists():
        n += 1
        dst = outdir / f"{slug(name)}_s{seed}_{n}{ext}"
    return dst


def fetch_comfy_takes(host, entry, outdir, name, seed, prompt_id):
    """Download a finished job's audio as <name>_s<seed>.ext, never overwriting a take."""
    takes = []
    for f in cq.files(entry):
        data = cq.fetch(host, f, timeout=300)
        dst = take_file(outdir, name, seed, Path(f["filename"]).suffix)
        dst.write_bytes(data)
        takes.append({"seed": seed, "file": dst, "prompt_id": prompt_id})
    score = (entry.get("outputs", {}).get("9") or {}).get("text")  # YuE2's ABC plan, editable
    if score and takes:
        takes[0]["file"].with_suffix(".abc").write_text(score[0] if isinstance(score, list) else str(score), encoding="utf-8")
    return takes


class RestGone(MwError):
    """The ACE-Step server stopped answering: the seeds that follow would only wait."""


def rest_task(host, payload, a):
    """Send one take to the ACE-Step server and wait for it: (task id, results)."""
    try:
        if a.src:
            resp = http_multipart(host + "/release_task", {"param_obj": json.dumps(payload)}, {"src_audio": a.src}, timeout=900)
        else:
            resp = http(host + "/release_task", payload, timeout=900)
    except urllib.error.HTTPError as e:
        raise MwError(f"the ACE-Step server refused the take: HTTP {e.code} {e.reason}")
    except (urllib.error.URLError, OSError) as e:
        raise RestGone(f"the ACE-Step server at {host} stopped answering ({type(e).__name__})")
    tid = (resp.get("data") or {}).get("task_id")
    if not tid:
        raise MwError(f"no task_id from ACE-Step: {json.dumps(resp)[:400]}")
    ts = time.time()
    while True:
        if time.time() - ts > a.timeout:
            raise RestGone(f"ACE-Step task {tid} timed out after {a.timeout} s")
        time.sleep(4)
        try:
            q = http(host + "/query_result", {"task_id_list": [tid]}, timeout=30)
        except (urllib.error.URLError, OSError):
            continue
        e = (q.get("data") or [{}])[0]
        if e.get("status") == 2:
            raise MwError(f"ACE-Step task failed: {json.dumps(e)[:500]}")
        if e.get("status") == 1:
            res = e.get("result") or "[]"
            return tid, json.loads(res) if isinstance(res, str) else res


def gen_rest(a, r, seeds, caption, lyrics, outdir):
    host = rest_host(a.host)
    try:
        if not a.dry_run:
            http(host + "/health", timeout=10)
    except (urllib.error.URLError, OSError) as e:
        raise MwError(f"no ACE-Step REST server at {host} ({type(e).__name__}); start it (see musicwright-generate references/acestep-rest.md) or use a comfy recipe")
    p = dict(r["params"])
    task = a.task or "text2music"
    takes, failed, warns, t0 = [], [], [], time.time()
    for i, s in enumerate(seeds):
        payload = {"audio_duration": a.duration, "audio_format": p.get("format", "wav"), "batch_size": 1,
                   "thinking": p.get("thinking", True), "prompt": caption or "", "lyrics": lyrics or "[instrumental]",
                   "use_random_seed": False, "seed": s}
        if a.bpm:
            payload["bpm"] = a.bpm
        if a.key:
            payload["key_scale"] = a.key
        if a.language:
            payload.update({"vocal_language": a.language, "use_cot_language": False})
        if task != "text2music":
            payload["task_type"] = task
            # With the planner on, servers before ACE-Step PR #1287 (2026-08-16) wrote audio codes from the
            # text alone and ignored the source; source tasks run without it (R-005 in musicwright-generate).
            payload.update({"thinking": False, "use_cot_caption": False, "use_cot_language": False})
        if task in BASE_TASKS:
            # DCW forced on turns base-model output into noise (ACE-Step issue #1259; R-20261017-6)
            payload["dcw_enabled"] = False
        if task in ("lego", "extract"):
            payload["track_name"] = a.track
        if task == "complete":
            payload["track_classes"] = [t.strip() for t in a.track.split(",")]
        if a.start is not None:
            payload["repainting_start"] = a.start
        if a.end is not None:
            payload["repainting_end"] = a.end
        if a.strength is not None:
            payload["audio_cover_strength"] = a.strength
        if a.cover_noise is not None:
            payload["cover_noise_strength"] = a.cover_noise
        if a.no_fsq:
            payload["task_type"] = "cover-nofsq"
        if a.model:
            payload["model"] = a.model
        if a.steps:
            payload["inference_steps"] = a.steps
        elif task in BASE_TASKS:
            payload["inference_steps"] = 50  # base checkpoints are 50-step models; the server default is turbo's 8
        if a.cfg is not None:
            payload["guidance_scale"] = a.cfg
        if a.shift is not None:
            payload["shift"] = a.shift
        if a.set:
            payload.update(json.loads(a.set))
        if s == seeds[0]:
            warns += rest_warnings(payload, task)
            plan, cover_warns = cover_plan(payload)
            warns += cover_warns
        if a.dry_run:
            takes.append({"seed": s, "payload": payload, **({"upload": {"src_audio": str(a.src)}} if a.src else {})})
            continue
        try:  # as on the ComfyUI route: a seed that fails does not take the others with it
            tid, res = rest_task(host, payload, a)
            files = [(item, http_get_bytes(item["file"] if item["file"].startswith("http") else host + item["file"])) for item in res if item.get("file")]
        except (MwError, urllib.error.URLError, OSError) as e:
            failed.append({"seed": s, "error": str(e)})
            if isinstance(e, RestGone):
                failed += [{"seed": x, "error": "not sent: the server had stopped answering"} for x in seeds[i + 1:]]
                break
            continue
        for item, data in files:
            dst = take_file(outdir, a.name, s, "." + payload["audio_format"])
            dst.write_bytes(data)
            take = {"seed": s, "file": dst, "task_id": tid, "metas": item.get("metas")}
            if task == "repaint" and a.src:
                g = outside_gain_db(a.src, dst, a.start or 0.0, a.end)
                take["outside_gain_db"] = g
                if g is not None and abs(g) >= 0.1:
                    warns.append(f"seed {s}: the audio outside the repaint window came back {g:+.2f} dB from the source, though none of "
                                 "it was regenerated: the ACE-Step server peak-normalises the whole result to -1 dBFS (ACE-Step issue "
                                 "#1374). When the rest of the track must keep its level, repaint through a ComfyUI recipe "
                                 "(acestep-xl-sft), which does not normalise")
            takes.append(take)
    if failed and not takes:
        raise MwError("; ".join(f"seed {f['seed']}: {f['error']}" for f in failed))
    ignored = [o for o in ("sampler", "scheduler", "planner") if getattr(a, o, None)]
    extra = {"ignored": ignored, "ignored_note": "the REST route has no sampler, scheduler or planner file choice"} if ignored else {}
    if warns:
        extra["warnings"] = warns
    if plan:
        extra["cover_plan"] = plan
    if a.dry_run:
        return {"ok": True, "dry_run": True, "host": host, "task": task, "jobs": takes, **extra}
    return {"ok": True, "host": host, "task": task, "params": {**p, **{k: v for k, v in payload.items() if k not in ("prompt", "lyrics", "seed")}},
            "elapsed_s": round(time.time() - t0), "takes": takes, **({"failed": failed} if failed else {}), **extra}


REST_TASKS = ("text2music", "cover", "repaint", "lego", "complete", "extract")
BASE_TASKS = ("lego", "complete", "extract")


# harvestwright: acestep15-issues-2026-12 https://github.com/ace-step/ACE-Step-1.5/issues tier - 2026-12-15
# Written fresh from the harvest notes: what ACE-Step 1.5's REST server (read at 2e59c9d, MIT) does without saying so.
# R-20261215-4 in musicwright-generate.
def rest_warnings(payload, task):
    """Warnings for REST fields the server drops or settings under which the seed does not fix the take."""
    warn = []
    if "timesteps" in payload:
        warn.append("the ACE-Step REST server drops `timesteps`: /release_task declares the field but never passes it on, so "
                    "the take uses inference_steps and shift (ACE-Step issue #1382; its fix, PR #1383, was closed unmerged)")
    if task == "text2music" and (payload.get("thinking") or payload.get("use_cot_caption", True) is not False):
        warn.append("this seed will not re-render this take: the server's planner samples without the seed (batch size 1, "
                    "ACE-Step PR #1283 open), and with thinking or caption rewrite on its output differs every run. "
                    "To lock seeds on this route, fish with --set '{\"thinking\": false, \"use_cot_caption\": false}' "
                    "and give --bpm and --key, or use a ComfyUI recipe, which seeds its planner")
    return warn + turbo_warnings(payload, task)


# harvestwright: acestep15-model-cards https://huggingface.co/ACE-Music tier - 2026-12-15
TURBO_SHIFTS = (1.0, 2.0, 3.0)
# The turbo model code takes up to 20 steps and API.md says 1-20, but the server cuts the request to 8 before the model
# sees it (service_generate_request.py at 2e59c9d, with an upstream test; R-20261222-3 in musicwright-generate).
TURBO_STEPS = 8


# harvestwright: gary4juce https://github.com/betweentwomidnights/gary4juce tier - 2026-12-22
# How ACE-Step 1.5's server (2e59c9d, MIT) reads a request field: its other names, its default, its number type.
REST_FIELDS = {
    "model": (("model", "model_name", "modelName", "dit_model", "ditModel"), "", str),
    "task_type": (("task_type", "taskType"), "text2music", str),
    "inference_steps": (("inference_steps", "inferenceSteps"), 8, int),
    "shift": (("shift",), 3.0, float),
    "guidance_scale": (("guidance_scale", "guidanceScale"), 1.0, float),  # the server's 7.0 is no choice of the user's
    "audio_cover_strength": (("audio_cover_strength", "audioCoverStrength", "cover_strength", "coverStrength"), 1.0, float),
    "cover_noise_strength": (("cover_noise_strength", "coverNoiseStrength"), 0.0, float),
}


def server_reads(payload, field):
    """The value the server ends up with. A number it cannot parse becomes its default: 20.5, "20.5" and 50.0 steps are 8."""
    names, default, kind = REST_FIELDS[field]
    v = next((payload[n] for n in names if payload.get(n) is not None), default)
    try:
        return int(v) if kind is int and isinstance(v, int) else kind(str(v).strip())
    except ValueError:
        return default


def turbo_warnings(payload, task):
    """What a turbo DiT does with the steps, shift and cfg it is sent. Applies when the request names a turbo model,
    or names none for a text2music, cover or repaint task (the server's default DiT is turbo). Upstream's turbo code
    at 2e59c9d: guidance forced to 1.0, at most TURBO_STEPS steps, and custom timesteps snapped to the 8-step
    schedules of shift 1, 2 and 3; the REST defaults are 8 steps and shift 3. Both caps follow the checkpoint's
    `is_turbo` flag, which turbo-continuous sets too."""
    model = server_reads(payload, "model")
    if task in BASE_TASKS or (model and "turbo" not in model):
        return []
    warn = []
    steps, shift, cfg = (server_reads(payload, k) for k in ("inference_steps", "shift", "guidance_scale"))
    continuous = "continuous" in model
    who = model or "the server's default DiT, if it is turbo,"
    if cfg != 1.0:
        warn.append(f"{who} forces guidance to 1.0, so cfg {cfg:g} does nothing: lower shift or use an sft recipe instead")
    if steps > TURBO_STEPS:
        warn.append(f"{who} runs at most {TURBO_STEPS} steps: the server clamps inference_steps {steps} to {TURBO_STEPS}, whatever "
                    "its API.md says about 1-20; more steps need an sft or base model")
        steps = TURBO_STEPS
    if not continuous and (steps != 8 or shift not in TURBO_SHIFTS):
        warn.append(f"{who} gets {steps} step{'' if steps == 1 else 's'} at shift {shift:g}, off the 8-step schedules for shift 1, 2 and 3 "
                    "that upstream's turbo code snaps custom timesteps to (acestep-v15-turbo-continuous takes shift 1-5); "
                    "untested here, so compare with steps 8 at shift 1, 2 or 3")
    return warn


# Written fresh from the harvest notes (gary4juce, above); the arithmetic is upstream's at 2e59c9d. R-20261222-3.
COVER_DITS = tuple("acestep-v15-" + m for m in ("turbo", "turbo-shift1", "turbo-shift3", "turbo-continuous", "sft", "base",
                                                "xl-turbo", "xl-sft", "xl-base"))


def cover_plan(payload):
    """What a REST cover does with its two strengths: ({"dit", "steps_run", "start_noise", "source_steps"}, [warnings]).

    `cover_noise_strength` starts the take from the source mixed with noise, at the schedule step nearest 1 - value, and
    skips the steps before it. `audio_cover_strength` is the share of the steps left that see the source at all, rounded
    down. Both are coarse on turbo's 8 steps. (None, []) for other tasks, for numbers no schedule can use and for a model
    that is not one of upstream's: the server swaps an unknown name for the model it has loaded."""
    model = server_reads(payload, "model")
    if server_reads(payload, "task_type") not in ("cover", "cover-nofsq") or (model and model not in COVER_DITS):
        return None, []
    n, shift, strength, noise = (server_reads(payload, k) for k in (
        "inference_steps", "shift", "audio_cover_strength", "cover_noise_strength"))
    if not all(map(math.isfinite, (shift, strength, noise))) or not 1 <= n <= 1000 or shift <= 0:
        return None, []
    if not model or "turbo" in model:
        n = min(n, TURBO_STEPS)
    levels = [shift * t / (1 + (shift - 1) * t) for t in (1 - i / n for i in range(n))]

    def start(x):
        return min(range(n), key=lambda i: abs(levels[i] - (1 - x))) if x > 0 else 0
    first = start(noise)
    run = n - first
    source = max(0, min(run, int(run * strength)))
    warn = []
    if noise > 0 and first == 0:
        low = next((i / 100 for i in range(1, 101) if start(i / 100)), None)
        warn.append(f"cover_noise_strength {noise:g} does nothing: the nearest of the {n} step{'' if n == 1 else 's'} is still pure noise; "
                    + (f"{low:g} is the lowest that does" if low else "one step has no later start"))
    if source == 0:
        low = next(i / 100 for i in range(1, 101) if int(run * (i / 100)))
        warn.append(f"audio_cover_strength {strength:g} of the {run} step{'' if run == 1 else 's'} that run rounds down to 0, so no step is steered by the source"
                    + ("" if first else " and the take ignores it") + f"; {low:g} gives one step")
    plan = {"dit": model or "turbo (assumed: no --model)", "steps_run": run, "start_noise": round(levels[first], 3), "source_steps": source}
    if first:
        plan["note"] = ("not on a Mac: the server's MLX backend, its default there, drops cover_noise_strength, so all "
                        f"{n} steps run from pure noise and {max(0, min(n, int(n * strength)))} see the source")
    return plan, warn


def outside_gain_db(src, take, start, end, rate=16000, margin=1.0):
    """Level of a repaint take against its source outside the window (minus a margin for the crossfades), in dB.
    Least-squares gain of take on source; None when the outside is silent or empty. 0 means the rest kept its level."""
    tmpd = tempfile.mkdtemp(prefix="mw_repaint_")
    try:
        x, y = decode_f32(src, rate, tmpd), decode_f32(take, rate, tmpd)
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)
    n = min(len(x), len(y)) // 2
    lo = max(0, int((start - margin) * rate))
    hi = n if end is None or end < 0 else min(n, int((end + margin) * rate))
    xy = xx = 0.0
    for f0, f1 in ((0, lo), (hi, n)):
        for i in range(2 * f0, 2 * f1):
            xy += x[i] * y[i]
            xx += x[i] * x[i]
    if xx < 1e-9 or xy <= 0:
        return None
    return round(20 * math.log10(xy / xx), 2)
TRACKS = ("woodwinds", "brass", "fx", "synth", "strings", "percussion",
          "keyboard", "guitar", "bass", "drums", "backing_vocals", "vocals")


def check_task(a, r):
    """Validate --task and its options before anything is created or sent."""
    task = a.task or "text2music"
    if getattr(a, "cover_noise", None) is not None or getattr(a, "no_fsq", False):
        if task != "cover" or r["route"] != "rest":
            raise MwError("--cover-noise and --no-fsq are for --task cover on the REST route (--recipe acestep-rest); "
                          "in ComfyUI --strength sets how far the take starts from the source")
        if a.cover_noise is not None and not 0 <= a.cover_noise <= 1:
            raise MwError(f"--cover-noise takes 0 to 1, got {a.cover_noise}")
    if task == "text2music":
        if a.src or a.track:
            raise MwError("--src and --track need --task (cover, repaint, lego, complete or extract)")
        a.task = None  # text2music is the default: the graph builders and the ledger read any set task as one with a source
        return
    if r.get("graph") == "yue2" and task == "cover":
        if a.strength is not None or getattr(a, "hints", False):
            raise MwError("YuE2 cover follows the melody transcribed from --src; --strength and --hints do not apply")
        if not a.src:
            raise MwError("--task cover needs --src, the audio to work from")
        a.src = need_file(a.src)
        return
    if r.get("graph") == "stableaudio3" and task == "cover":
        a.strength = 0.5 if a.strength is None else a.strength
        if getattr(a, "hints", False) or a.track:
            raise MwError("--hints and --track are for ACE-Step; a Stable Audio 3 cover takes --src and --strength")
        if not 0 < a.strength < 1:  # also refuses NaN
            raise MwError(f"--strength goes from 0 to 1, both ends excluded, got {a.strength}: 0.5 keeps chords and beat, 0.2 little")
        if not a.src:
            raise MwError("--task cover needs --src, the audio to work from")
        a.src = need_file(a.src)
        want = a.duration or 381.0  # a second over the limit is enough to see that a file is too long
        a.duration, peak = head_of(a.src, min(want, 381.0)) if want > 0 else (0.0, None)
        if not 0.1 <= a.duration <= 380:
            raise MwError("Stable Audio 3 starts from 0.1 to 380 s of sound: cut the source first, or pass --duration to use its start")
        if peak < -80:
            raise MwError(f"{a.src} is silent" + (f" in its first {a.duration:g} s" if want < 381 else "") + ": there is nothing to follow")
        a.src_gain = max(0, int(-6 - peak))
        return
    if r.get("graph") == "acestep-sft-pack":
        raise MwError(f"{a.recipe} does text to music only; for --task {task} use --recipe acestep-xl-sft in ComfyUI or acestep-rest")
    if r["route"] != "rest" and not (r.get("graph") == "acestep15" and task in COMFY_TASKS):
        raise MwError(f"--task {task} runs on the ACE-Step REST server; use --recipe acestep-rest (in ComfyUI the ACE-Step recipes do cover and repaint, acestep-xl-base does extract, stable-audio3-medium does cover)")
    if r["route"] != "rest" and task == "extract" and "extract" not in r.get("tasks", ()):
        raise MwError("--task extract in ComfyUI needs the base checkpoint: use --recipe acestep-xl-base (or acestep-rest)")
    if getattr(a, "hints", False) and (task != "cover" or r["route"] == "rest"):
        raise MwError("--hints is for --task cover on an ACE-Step ComfyUI recipe (REST cover already uses the source's audio codes)")
    if task == "cover" and a.strength is not None and not math.isfinite(a.strength):
        raise MwError(f"--strength takes 0 to 1, got {a.strength}")
    if getattr(a, "hints", False) and a.strength is not None:
        raise MwError("--hints runs at denoise 1, so --strength does not apply")
    if task == "cover" and r["route"] != "rest" and a.strength is None:
        a.hints = True
    if not a.src:
        raise MwError(f"--task {task} needs --src, the audio to work from")
    a.src = need_file(a.src)
    if task in ("lego", "extract", "complete"):
        if not a.track:
            raise MwError(f"--task {task} needs --track, one of: {', '.join(TRACKS)}" + (" (comma separated for complete)" if task == "complete" else ""))
        names = [t.strip() for t in a.track.split(",")] if task == "complete" else [a.track]
        bad = [t for t in names if t not in TRACKS]
        if bad:
            raise MwError(f"unknown track {', '.join(bad)}; ACE-Step knows {', '.join(TRACKS)} (a flute is woodwinds)")
    elif a.track:
        raise MwError(f"--track is for lego, extract and complete, not {task}")
    if a.duration is None:
        a.duration = probe(a.src)["duration_s"]


TAGGABLE = (".flac", ".ogg", ".opus")


def tag_take(f, meta, seed, take_id):
    """Write provenance into a FLAC/OGG take as Vorbis comments, keeping its other tags (loop tags too).

    Idea from Plenio Music Production System (Apache-2.0), which stores the release record inside the FLAC.
    WAV and MP3 are skipped (the ledger still holds the row). Returns the tags written, or None."""
    f = Path(f)
    if f.suffix.lower() not in TAGGABLE:
        return None
    tags = {"MUSICWRIGHT_TAKE": take_id, "MUSICWRIGHT_RECIPE": meta.get("recipe"), "MUSICWRIGHT_MODEL": meta.get("model"),
            "MUSICWRIGHT_SEED": seed, "COMMENT": meta.get("caption"), "LYRICS": meta.get("lyrics"),
            "ENCODED_BY": f"musicwright {VERSION}"}
    tags = {k: str(v) for k, v in tags.items() if v not in (None, "")}
    try:
        retag(f, tags)
    except (MwError, OSError):
        return None
    return tags


def take_row(f, t, meta):
    """Measure a downloaded take and build its ledger row from the gen settings in meta."""
    if tag_take(f, meta, t["seed"], f.stem):
        t["tagged"] = True
    m = measure_file(f)
    t["file"] = str(f.resolve())
    t["measure"] = {k: m[k] for k in ("duration_s", "lufs_i", "true_peak_dbtp", "tail_silence_s", "warnings")}
    return {"type": "take", "date": now(), "take": f.stem, "file": t["file"], **meta, "seed": t["seed"],
            **({"prompt_id": t["prompt_id"]} if t.get("prompt_id") else {}), "measure": t["measure"]}


def collect_queued(a):
    """Fetch the takes of earlier --no-wait jobs logged as queued rows in the ledger."""
    led = find_ledger(a.collect)
    if not led:
        raise MwError(f"no ledger.jsonl at or above {a.collect}")
    rows = read_jsonl(led)
    closed = {x.get("prompt_id") for x in rows if x.get("type") in ("take", "queue_error")}
    queued = [x for x in rows if x.get("type") == "queued" and x["prompt_id"] not in closed]
    takes, pending, failed = [], [], []
    for q in queued:
        host, pid = q["host"], q["prompt_id"]
        try:
            where = cq.place(host, pid)
            entry = cq.call(host, "/history/" + pid, timeout=15).get(pid) if where == "done" else None
        except cq.NO_ANSWER as e:
            pending.append({"prompt_id": pid, "seed": q["seed"], "why": f"{host} unreachable ({type(e).__name__})"})
            continue
        error = cq.failure(entry) if entry else None if where else "ComfyUI no longer has this job: it was restarted, or its history was cleared"
        if error:
            append_jsonl(led, {"type": "queue_error", "date": now(), "prompt_id": pid, "seed": q["seed"], "error": error})
            failed.append({"prompt_id": pid, "seed": q["seed"], "error": error})
            continue
        if not entry:
            pending.append({"prompt_id": pid, "seed": q["seed"]})
            continue
        outdir = Path(q["out"])
        outdir.mkdir(parents=True, exist_ok=True)
        meta = {k: q.get(k) for k in ("route", "recipe", "model", "caption", "lyrics", "duration_s", "bpm", "key", "params", "host")}
        try:
            got = fetch_comfy_takes(host, entry, outdir, q["name"], q["seed"], pid)
        except cq.QueueError as e:
            pending.append({"prompt_id": pid, "seed": q["seed"], "why": str(e)})
            continue
        for t in got:
            append_jsonl(led, take_row(Path(t["file"]), t, meta))
            takes.append(t)
    res = {"ok": True, "ledger": str(led.resolve()), "takes": takes, "pending": pending, "failed": failed}
    res["next"] = ("run mw.py gen --collect again later for the pending jobs" if pending else
                   "mw.py sheet <takes> --out sheets/<name>.png, look at it, then ask the listener and record mw.py verdict")
    return res


def cmd_gen(a):
    if a.collect:
        return collect_queued(a)
    rs = recipes()
    if a.recipe not in rs:
        raise MwError(f"unknown recipe {a.recipe}; choose from {', '.join(sorted(rs))}")
    r = rs[a.recipe]
    check_task(a, r)
    if a.language and a.language not in ACE_LANGUAGES:
        raise MwError(f"unknown --language {a.language}; ACE-Step 1.5 takes {', '.join(ACE_LANGUAGES)}")
    if a.no_wait and r["route"] != "comfy":
        raise MwError("--no-wait is for ComfyUI recipes; the REST route waits for each take")
    if a.duration is None:
        a.duration = 120.0
    caption = a.caption
    if a.caption_file:
        caption = Path(a.caption_file).read_text(encoding="utf-8").strip()
    if not caption and a.task != "extract":
        raise MwError("give --caption or --caption-file")
    if r.get("graph") == "yue2" and not (a.lyrics or a.lyrics_file or a.sections):
        raise MwError("YuE2 sings from lyrics: give --lyrics, --lyrics-file or --sections")
    lyrics = a.lyrics
    if a.lyrics_file:
        lyrics = Path(a.lyrics_file).read_text(encoding="utf-8")
    lyrics = lyrics or sections_to_lyrics(a.sections)
    if a.seeds:
        seeds = [int(s) for s in a.seeds.split(",")]
    else:
        base = int(time.time()) % 90000 + 1000
        seeds = [base + i * 111 for i in range(a.takes)]
    outdir = Path(a.out)
    if not a.dry_run:
        outdir.mkdir(parents=True, exist_ok=True)
    fn = gen_comfy if r["route"] == "comfy" else gen_rest
    res = fn(a, r, seeds, caption, lyrics, outdir)
    warns = tag_conflicts(caption, lyrics)
    model = r.get("model")
    if a.task == "cover" and r.get("cover_licence"):  # a helper model stricter than the recipe's own (R-20261222-6)
        warns.append(r["cover_licence"])
        model = f"{model}; {r['cover_licence']}"  # the ledger row and the file's tags say it too
    if r["route"] == "rest" or r.get("graph") in ACE_GRAPHS:
        warns += language_warnings(lyrics, sent_language(r, res))
        # lyrics sung faster than upstream's example songs (R-20261215-1 in musicwright-generate)
        warns += [m for c, m in promptlint.lint("", lyrics, duration=a.duration) if c == "lyric-rate"]
    if warns:
        res["warnings"] = res.get("warnings", []) + warns
    if res.get("dry_run"):
        return res
    led = find_ledger(outdir) or (outdir / "ledger.jsonl")
    meta = {"route": r["route"], "recipe": a.recipe, "model": model, "caption": caption, "lyrics": lyrics,
            "duration_s": a.duration, "bpm": a.bpm, "key": a.key, "params": res.get("params"), "host": res.get("host"),
            **({"task": a.task, "src": str(Path(a.src).resolve()), "track": a.track} if a.task else {})}
    if res.get("queued"):
        for j in res["jobs"]:
            append_jsonl(led, {"type": "queued", "date": now(), "prompt_id": j["prompt_id"], "seed": j["seed"],
                               "name": a.name, "out": str(outdir.resolve()), **meta})
        res["ledger"] = str(led.resolve())
        return res
    for t in res["takes"]:
        append_jsonl(led, take_row(Path(t["file"]), t, meta))
    res["ledger"] = str(led.resolve())
    res["next"] = "mw.py sheet <takes> --out sheets/<name>.png, look at it, then ask the listener and record mw.py verdict"
    return res


# ---------------------------------------------------------------- lyric checks

TAG_INSTRUMENTS = {
    "guitar": ("guitar",), "piano": ("piano", "keys", "keyboard"), "violin": ("violin", "fiddle", "strings"),
    "cello": ("cello", "strings"), "strings": ("strings", "violin", "cello", "orchestra"), "bass": ("bass",),
    "drum": ("drum", "percussion", "beat"), "sax": ("sax",), "trumpet": ("trumpet", "brass", "horn"),
    "brass": ("brass", "trumpet", "horn", "trombone"), "flute": ("flute", "woodwind"), "synth": ("synth", "electronic"),
    "organ": ("organ",), "harp": ("harp",), "banjo": ("banjo",), "accordion": ("accordion",), "ukulele": ("ukulele",),
    "harmonica": ("harmonica",), "choir": ("choir", "choral"), "rap": ("rap", "hip hop", "hip-hop"),
}
TAG_VOICES = {"male": ("female",), "female": ("male",)}


def tag_conflicts(caption, lyrics):
    """Warnings for section tags naming an instrument or voice the caption does not."""
    cap = " " + (caption or "").lower() + " "
    warn = []
    instrumental = "instrumental" in cap
    for tag in re.findall(r"\[([^\]]+)\]", lyrics or ""):
        t = tag.lower()
        for word, ok in TAG_INSTRUMENTS.items():
            if re.search(r"\b" + word, t) and not any(w in cap for w in ok):
                warn.append(f"[{tag}] names {word}, which the caption does not")
        for word, clash in TAG_VOICES.items():
            if re.search(r"\b" + word + r"\b", t):
                if instrumental:
                    warn.append(f"[{tag}] asks for a {word} voice but the caption says instrumental")
                elif any(re.search(r"\b" + c + r"\b", cap) for c in clash) and not re.search(r"\b" + word + r"\b", cap):
                    warn.append(f"[{tag}] asks for a {word} voice; the caption describes a {clash[0]} one")
    return sorted(set(warn))


# harvestwright: comfyui-wiki-acestep https://comfyui-wiki.com/en/tutorial/advanced/audio/ace-step/ace-step-v1 tier - 2026-12-08
# Written fresh. The codes are the `language` options of ComfyUI's TextEncodeAceStepAudio1.5 node, which are also the
# REST server's `vocal_language` values (VALID_LANGUAGES in ACE-Step 1.5, MIT); both read 2026-12-08.
ACE_LANGUAGES = (
    "ar", "az", "bg", "bn", "ca", "cs", "da", "de", "el", "en", "es", "fa", "fi", "fr", "he", "hi", "hr", "ht", "hu",
    "id", "is", "it", "ja", "ko", "la", "lt", "ms", "ne", "nl", "no", "pa", "pl", "pt", "ro", "ru", "sa", "sk", "sr",
    "sv", "sw", "ta", "te", "th", "tl", "tr", "uk", "ur", "vi", "yue", "zh", "unknown")
# first word of a letter's Unicode name -> what to call the script, and the codes written in it
LYRIC_SCRIPTS = {
    "HIRAGANA": ("Japanese kana", ("ja",)), "KATAKANA": ("Japanese kana", ("ja",)), "HANGUL": ("Hangul", ("ko",)),
    "CJK": ("Chinese characters", ("zh", "yue", "ja")), "CYRILLIC": ("Cyrillic", ("ru", "uk", "bg", "sr")),
    "ARABIC": ("Arabic script", ("ar", "fa", "ur")), "DEVANAGARI": ("Devanagari", ("hi", "ne", "sa")),
    "HEBREW": ("Hebrew", ("he",)), "GREEK": ("Greek", ("el",)), "THAI": ("Thai", ("th",)), "BENGALI": ("Bengali", ("bn",)),
    "TAMIL": ("Tamil", ("ta",)), "TELUGU": ("Telugu", ("te",)), "GURMUKHI": ("Gurmukhi", ("pa",)),
}
V1_LANGUAGE_LINE = re.compile(r"\[([A-Za-z]{2,3})\]")  # a line that starts with a code; counted only when in ACE_LANGUAGES


def sent_language(r, res):
    """The lyric language an ACE-Step gen result carries: the ComfyUI graph's `language`, or the REST
    `vocal_language`. None when the REST planner is left to detect it (no code sent, use_cot_language on)."""
    if r["route"] != "rest":
        return (res.get("params") or {}).get("language", "en")
    sent = res["jobs"][0]["payload"] if res.get("dry_run") else res.get("params") or {}
    return sent.get("vocal_language") or ("en" if sent.get("use_cot_language") is False else None)


def language_warnings(lyrics, language):
    """Warnings for ACE-Step 1.5 lyrics that disagree with the language code sent beside them.

    The usual ACE-Step 1.5 form is lyrics in their own script under one language code. Guides for ACE-Step V1 say
    to romanise each line and start it with a code ([zh], [ko]). That form is rare in 1.5's own examples (6 of the
    200 in examples/text2music at ca1e85f, two with a code alone on a line), not absent, so it is named, not refused.
    """
    warn, coded, counts, latin = [], {}, {}, 0
    for n, line in enumerate((lyrics or "").splitlines(), 1):
        line = line.strip()
        m = V1_LANGUAGE_LINE.match(line)
        if m and m.group(1).lower() in ACE_LANGUAGES:
            coded.setdefault(m.group(1).lower(), []).append(n)
            continue
        for ch in re.sub(r"\[[^\]]*\]", " ", line):
            if not ch.isalpha():
                continue
            script = unicodedata.name(ch, "").split(" ")[0]
            if script == "LATIN":
                latin += 1
            elif script in LYRIC_SCRIPTS:
                counts[script] = counts.get(script, 0) + 1
    for code, lines in coded.items():
        warn.append(f"{len(lines)} lyric line(s) from line {lines[0]} start with [{code}]: a per-line language code is the "
                    f"ACE-Step V1 form, rare in 1.5's own examples; the usual 1.5 form is the lyrics in their own script with --language {code}")
    if not counts or language in (None, "unknown") or sum(counts.values()) <= latin:
        return warn
    kana = [s for s in ("HIRAGANA", "KATAKANA") if s in counts]  # Japanese mixes kana with Chinese characters
    name, codes = LYRIC_SCRIPTS[kana[0] if kana else max(counts, key=counts.get)]
    if language not in codes:
        warn.append(f"the lyrics are in {name} but the language sent is {language}: pass --language {' or '.join(codes)}")
    return warn


def lyric_words(text):
    text = re.sub(r"\[[^\]]*\]", " ", text or "")
    return re.findall(r"[a-z0-9']+", text.lower().replace("\u2019", "'"))


def word_errors(ref, hyp):
    """Levenshtein distance between two word lists."""
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i]
        for j, h in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h)))
        prev = cur
    return prev[-1]


def lyric_score(lyrics, transcript, line_hit=0.5):
    ref, hyp = lyric_words(lyrics), lyric_words(transcript)
    if not ref:
        raise MwError("the lyrics hold no words once section tags are stripped")
    heard = set(hyp)
    missed = []
    lines = [l for l in (lyrics or "").splitlines() if lyric_words(l)]
    for line in lines:
        w = lyric_words(line)
        if sum(x in heard for x in w) / len(w) < line_hit:
            missed.append(line.strip())
    wer = word_errors(ref, hyp) / len(ref)
    return {"wer": round(wer, 3), "ref_words": len(ref), "heard_words": len(hyp),
            "lines": len(lines), "missed_lines": missed}


# ffmpeg decodes, not faster-whisper: its own reader calls av.open(metadata_errors=...), which PyAV 19 no longer accepts.
# A GPU without the CUDA 12 libraries fails only at the first encode, so that error falls back to the CPU.
# No vad_filter: it is trained on speech and drops singing over a band, so sung words count as missing.
WHISPER_SNIPPET = ("import subprocess, sys\nimport numpy\nfrom faster_whisper import WhisperModel\n"
                   "p = subprocess.run([sys.argv[3], '-v', 'error', '-i', sys.argv[1], '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'], capture_output=True)\n"
                   "p.returncode and sys.exit('ffmpeg could not read the audio: ' + p.stderr.decode('utf-8', 'replace'))\n"
                   "x = numpy.frombuffer(p.stdout, numpy.float32)\n"
                   "def text(dev):\n"
                   " segs, _ = WhisperModel(sys.argv[2], device=dev, compute_type='auto').transcribe(x, condition_on_previous_text=False)\n"
                   " return ' '.join(s.text.strip() for s in segs)\n"
                   "try: t = text('auto')\n"
                   "except RuntimeError as e:\n"
                   " if 'cannot be loaded' not in str(e): raise\n"
                   " t = text('cpu')\n"
                   "sys.stdout.write(t)\n")


def whisper_text(path, model):
    try:
        import faster_whisper  # noqa: F401
        cmd = [sys.executable, "-c", WHISPER_SNIPPET, str(path), model, ffmpeg_bin()]
    except ImportError:
        if not shutil.which("uv"):
            raise MwError("faster-whisper is not installed: pip install faster-whisper, or install uv, "
                          "or pass --transcript with text from another recogniser")
        cmd = ["uv", "run", "--no-project", "--with", "faster-whisper", "python", "-c", WHISPER_SNIPPET, str(path), model, ffmpeg_bin()]
    p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise MwError("transcript failed: " + (p.stderr or "").strip()[-400:])
    return p.stdout


def cmd_lyriccheck(a):
    lyrics = Path(a.lyrics_file).read_text(encoding="utf-8")
    rows = []
    for take in a.takes:
        if a.transcript:
            text = Path(a.transcript).read_text(encoding="utf-8")
        else:
            if not Path(take).is_file():
                raise MwError(f"no such file: {take}")
            text = whisper_text(take, a.model)
        r = {"file": str(take), **lyric_score(lyrics, text)}
        if a.show_text:
            r["transcript"] = text.strip()
        rows.append(r)
        led = find_ledger(Path(take).resolve().parent)
        if led and not a.transcript:
            append_jsonl(led, {"type": "lyriccheck", "date": now(), "file": str(Path(take).resolve()),
                               "wer": r["wer"], "missed_lines": len(r["missed_lines"])})
    rows.sort(key=lambda r: r["wer"])
    return {"ok": True, "takes": rows,
            "note": "word error rate against the lyrics: a screen for intelligibility, not a verdict; listen to the best"}


# ---------------------------------------------------------------- doctor

def cmd_doctor(a):
    rep = {"ok": True, "musicwright": VERSION, "python": sys.version.split()[0], "platform": sys.platform}
    try:
        v = run([ffmpeg_bin(), "-version"]).stdout.splitlines()[0]
        rep["ffmpeg"] = v
        filters = run([ffmpeg_bin(), "-hide_banner", "-filters"]).stdout
        rep["ffmpeg_filters_missing"] = [f for f in ("ebur128", "loudnorm", "showspectrumpic", "sidechaincompress", "acrossfade",
                                                                       "astats", "asetnsamples", "ametadata", "anullsink", "amerge", "highshelf") if f not in filters]
        if not has_encoder("libvorbis"):
            rep["ffmpeg_hint"] = ("optional, for better OGG files: this ffmpeg has no libvorbis, and its own Vorbis encoder is plainer. On a Mac: "
                                  "brew install ffmpeg-full, then point MUSICWRIGHT_FFMPEG at its bin/ffmpeg")
    except MwError as e:
        rep["ffmpeg"] = None
        rep["ffmpeg_error"] = str(e)
    try:
        import librosa  # noqa: F401
        rep["librosa"] = librosa.__version__
    except ImportError:
        rep["librosa"] = None
        rep["librosa_hint"] = "optional, for analyze; uv run --no-project --python 3.12 --with librosa --with soundfile python mw.py analyze ..."
    rep["fluidsynth"] = fluidsynth_bin()
    try:
        rep["soundfont"] = str(soundfont()) if soundfont() else None
    except MwError as e:
        rep["soundfont"] = None
        rep["soundfont_error"] = str(e)
    if not (rep["fluidsynth"] and rep["soundfont"]):
        rep["render_hint"] = "optional, for render: FluidSynth (LGPL) and a General MIDI SoundFont; without them render uses its built-in sketch synth"
    rep["basic_pitch"] = shutil.which("basic-pitch")
    rep["askwright"] = askwright_script()
    if not rep["askwright"]:
        rep["askwright_hint"] = "optional, for sound-test pages: install the askwright plugin, or set MUSICWRIGHT_ASKWRIGHT or askwright in the studio config.json to its ask.py"
    rep["studio"] = str(studio_dir())
    rep["studio_exists"] = studio_dir().exists()
    hosts = []
    music_like = re.compile(r"ace|music|audio|yue|song|diffrhythm", re.I)
    for h in comfy_hosts(a.host):
        e = {"host": h}
        try:
            st = http(h + "/system_stats", timeout=4)
            dev = (st.get("devices") or [{}])[0]
            e.update(up=True, comfyui=(st.get("system") or {}).get("comfyui_version"), device=dev.get("name"),
                     vram_gb=round((dev.get("vram_total") or 0) / 2 ** 30, 1))
            dm = http(h + "/models/diffusion_models", timeout=5) + http(h + "/models/checkpoints", timeout=5)
            e["music_models"] = [m for m in dm if music_like.search(m)]
            q = http(h + "/queue", timeout=5)
            e["queue"] = {"running": len(q.get("queue_running", [])), "pending": len(q.get("queue_pending", []))}
        except (urllib.error.URLError, OSError, ValueError) as ex:
            e.update(up=False, error=type(ex).__name__)
        hosts.append(e)
    rep["comfyui"] = hosts
    rh = rest_host(None)
    try:
        hz = http(rh + "/health", timeout=4)
        rep["acestep_rest"] = {"host": rh, "up": True, "health": hz}
    except (urllib.error.URLError, OSError, ValueError) as ex:
        rep["acestep_rest"] = {"host": rh, "up": False, "error": type(ex).__name__}
    have = {m for h in hosts for m in h.get("music_models", [])}
    def has_node(node):
        for h in hosts:
            if h.get("up"):
                try:
                    if node in http(h["host"] + "/object_info/" + node, timeout=10):
                        return True
                except (urllib.error.URLError, OSError, ValueError):
                    pass
        return False
    rep["recipes_runnable"] = [k for k, r in recipes().items()
                               if (r["route"] == "comfy" and (r["params"].get("unet") or r["params"]["checkpoint"]) in have
                                   and (not r.get("needs_node") or has_node(r["needs_node"])))
                               or (r["route"] == "rest" and rep["acestep_rest"]["up"])]
    return rep


# ---------------------------------------------------------------- argparse

class Parser(argparse.ArgumentParser):
    """Takes a list that starts with a minus as an option's value (--pans -0.2,0.25), as Python 3.14 does; older ones refuse it."""

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self._negative_number_matcher = re.compile(r"-\.?\d")


def build_parser():
    ap = Parser(prog="mw.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=VERSION)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("doctor", help="what is installed and reachable")
    s.add_argument("--host", help="ComfyUI hosts, comma separated (default MUSICWRIGHT_COMFYUI or studio config)")
    s.set_defaults(fn=cmd_doctor)

    s = sub.add_parser("new", help="scaffold a music project folder")
    s.add_argument("dir")
    s.add_argument("--name", required=True)
    s.add_argument("--use", required=True, choices=["game-loop", "game-cue", "film-cue", "listening", "song"])
    s.add_argument("--duration", type=float, default=120)
    s.add_argument("--preset", help="loudness preset (default by use)")
    s.set_defaults(fn=cmd_new)

    s = sub.add_parser("gen", help="render takes")
    s.add_argument("--recipe", default="acestep-xl-sft", help="see references/recipes.json")
    s.add_argument("--caption", help="what it sounds like: genre, instruments, mood, production")
    s.add_argument("--caption-file")
    s.add_argument("--lyrics", help="lyrics or section tags; default [Instrumental]")
    s.add_argument("--lyrics-file")
    s.add_argument("--sections", help="section tags joined by |, e.g. 'Intro - soft flute|Verse - melody|Outro - fade'")
    s.add_argument("--duration", type=float, help="seconds; default 120, or the --src length for source tasks")
    s.add_argument("--bpm", type=int)
    s.add_argument("--key", help="e.g. 'A minor', 'D major'")
    s.add_argument("--language", metavar="CODE", help="ACE-Step: the language the lyrics are in, e.g. ja, ko, zh, es (ComfyUI `language`, REST `vocal_language`); default en in ComfyUI, the planner's guess on REST")
    s.add_argument("--seeds", help="comma separated; default random")
    s.add_argument("--takes", type=int, default=3, help="number of seeds when --seeds is not given")
    s.add_argument("--name", default="take")
    s.add_argument("--out", default="takes")
    s.add_argument("--host", help="ComfyUI hosts (comma list) or the REST host")
    s.add_argument("--cfg", type=float)
    s.add_argument("--steps", type=int)
    s.add_argument("--sampler")
    s.add_argument("--scheduler")
    s.add_argument("--shift", type=float)
    s.add_argument("--planner", help="ACE-Step planner LM file (clip_name2)")
    s.add_argument("--set", help="JSON object of recipe param overrides")
    s.add_argument("--task", choices=REST_TASKS, help="work from --src: cover and repaint on REST or the ACE-Step ComfyUI recipes; cover on stable-audio3-medium (variations of an instrumental loop); extract on acestep-xl-base in ComfyUI; lego, complete, extract on REST with a base model")
    s.add_argument("--src", help="source audio for --task (uploaded to the server)")
    s.add_argument("--track", help="lego/extract: the part, e.g. woodwinds or percussion; complete: comma list")
    s.add_argument("--start", type=float, help="repaint/lego window start, seconds")
    s.add_argument("--end", type=float, help="repaint/lego window end, seconds (-1 = end)")
    s.add_argument("--hints", action="store_true", help="cover in ComfyUI, the default unless --strength is given: follow the source's semantic hints (its audio codes) through MWAceStep15CoverGuider instead of a partial denoise")
    s.add_argument("--strength", type=float, help="cover: how closely to follow the source, 0-1 (REST: the share of steps steered by the source; ComfyUI: denoise = 1 - strength, in place of semantic hints; Stable Audio 3: 0.5 when not given)")
    s.add_argument("--cover-noise", type=float, metavar="0-1", help="REST cover: start from the source mixed with noise instead of pure noise; higher stays closer (cover_noise_strength); a server on a Mac ignores it")
    s.add_argument("--no-fsq", action="store_true", help="REST cover: steer by the source's full latents instead of its 5 Hz codes (task cover-nofsq)")
    s.add_argument("--model", help="REST route: DiT the server should use, e.g. acestep-v15-base")
    s.add_argument("--timeout", type=int, default=3600, help="ComfyUI: seconds for one take, from the start of its render; time behind other jobs is not counted")
    s.add_argument("--no-wait", action="store_true", help="ComfyUI: queue the jobs, log them as queued and return")
    s.add_argument("--collect", metavar="DIR", help="fetch, measure and log the finished --no-wait jobs in DIR's ledger")
    s.add_argument("--lora", action="append", metavar="NAME[:STRENGTH]", help="ComfyUI: LoRA/LoKr file in models/loras, strength default 1.0; repeat to stack")
    s.add_argument("--dry-run", action="store_true", help="print the graph or payload, submit nothing")
    s.set_defaults(fn=cmd_gen)

    s = sub.add_parser("lora-check", help="check a LoRA/LoKr/LoHa adapter's keys, shapes and zero weights against an ACE-Step 1.5 ComfyUI model; --install copies it to loras/")
    s.add_argument("adapter", help=".safetensors adapter, e.g. Side-Step's lokr_weights.safetensors")
    s.add_argument("--unet", required=True, help="the ComfyUI diffusion model file it should load on")
    s.add_argument("--install", metavar="DIR", help="copy it here when it fits (ComfyUI models/loras)")
    s.add_argument("--name", help="file name for --install, e.g. the trigger word")
    s.set_defaults(fn=cmd_lora_check)

    s = sub.add_parser("lyriccheck", help="screen sung takes: faster-whisper transcript vs the lyrics, word error rate and missed lines")
    s.add_argument("takes", nargs="+")
    s.add_argument("--lyrics-file", required=True, help="the lyrics the takes were made from; section tags are ignored")
    s.add_argument("--model", default="large-v3", help="faster-whisper model name")
    s.add_argument("--transcript", help="text file to score instead of running faster-whisper")
    s.add_argument("--show-text", action="store_true", help="include the transcript")
    s.set_defaults(fn=cmd_lyriccheck)

    s = sub.add_parser("measure", help="loudness, peaks, silences")
    s.add_argument("files", nargs="+")
    s.add_argument("--silence-db", type=float, default=-50.0)
    s.add_argument("--silence-min", type=float, default=0.3)
    s.set_defaults(fn=cmd_measure)

    s = sub.add_parser("sheet", help="spectrogram + waveform contact sheet")
    s.add_argument("files", nargs="+")
    s.add_argument("--out", required=True)
    s.add_argument("--width", type=int, default=1200)
    s.add_argument("--spec-height", type=int, default=240)
    s.add_argument("--wave-height", type=int, default=70)
    s.add_argument("--max-hz", type=int, default=8000)
    s.add_argument("--measure", action="store_true", help="also measure each take")
    s.set_defaults(fn=cmd_sheet)

    s = sub.add_parser("master", help="two-pass loudness normalisation to a preset; --shared-gain gives several files one gain")
    s.add_argument("input", nargs="+")
    s.add_argument("--shared-gain", action="store_true", help="several files, one gain and no limiter, so their level differences are kept; the loudest lands on the target and --out is a folder")
    s.add_argument("--preset", help="loudness preset (default streaming; with only --lufs/--tp the result is named custom)")
    s.add_argument("--lufs", type=float)
    s.add_argument("--tp", type=float)
    s.add_argument("--lra", type=float, help="squeeze the loudness range to this many LU (loudnorm, 1 to 20; newer ffmpeg to 50); default: keep the source's range")
    s.add_argument("--peak", type=float, help="instead of loudness: gain so the sample peak sits here (-6 for a mastering engineer); no limiter, source rate")
    s.add_argument("--rate", type=int, default=48000)
    s.add_argument("--out")
    s.set_defaults(fn=cmd_master)

    s = sub.add_parser("edit", help="trim, fade, convert")
    s.add_argument("input")
    s.add_argument("--out", required=True)
    s.add_argument("--start", type=float)
    s.add_argument("--end", type=float)
    s.add_argument("--fade-in", type=float)
    s.add_argument("--fade-out", type=float)
    s.add_argument("--rate", type=int)
    s.add_argument("--lean", help="even out the two sides: auto, or the lean_db mixcheck printed; turns the louder side down")
    s.set_defaults(fn=cmd_edit)

    s = sub.add_parser("join", help="crossfade movements into one cue")
    s.add_argument("files", nargs="+")
    s.add_argument("--out", required=True)
    s.add_argument("--xfade", type=float, default=2.0)
    s.add_argument("--lengths", help="seconds each part holds before its crossfade, comma separated")
    s.add_argument("--fade-out", type=float)
    s.set_defaults(fn=cmd_join)

    s = sub.add_parser("loop", help="make a seamless loop")
    s.add_argument("input")
    s.add_argument("--out", required=True)
    s.add_argument("--start", type=float)
    s.add_argument("--end", type=float)
    s.add_argument("--bars", type=int, help="loop exactly this many bars (needs --bpm)")
    s.add_argument("--bpm", type=float)
    s.add_argument("--beats-per-bar", type=int, default=4)
    s.add_argument("--xfade", type=float, default=1.5)
    s.add_argument("--intro-from", type=float, metavar="S",
                   help="keep the take from S seconds up to --start as an intro that plays once, with the loop's points in the file")
    s.add_argument("--rate", type=int, default=48000)
    s.add_argument("--ogg", action="store_true", help="also write an OGG with LOOPSTART/LOOPLENGTH tags")
    s.add_argument("--bits", type=int, choices=[16, 24], default=16, help="WAV depth: 16 is dithered, 24 needs no dither")
    s.set_defaults(fn=cmd_loop)

    s = sub.add_parser("seam", help="score a loop seam")
    s.add_argument("files", nargs="+")
    s.add_argument("--chords", action="store_true", help="also compare the notes in the last and first second (uncalibrated)")
    s.add_argument("--bars", type=int, help="bars in the loop: also read the level change at each bar line inside, to compare the seam with")
    s.set_defaults(fn=cmd_seam)

    s = sub.add_parser("diff", help="write what changed between two aligned versions as audio")
    s.add_argument("a")
    s.add_argument("b")
    s.add_argument("--out", required=True)
    s.add_argument("--raw", action="store_true", help="no level match before subtracting")
    s.add_argument("--rate", type=int, default=48000)
    s.set_defaults(fn=cmd_diff)

    s = sub.add_parser("duck", help="duck music under dialogue or a video's sound")
    s.add_argument("music")
    s.add_argument("--under", required=True, help="dialogue audio or a video whose sound keys the duck")
    s.add_argument("--out", required=True)
    s.add_argument("--music-gain", type=float, default=0.0, help="dB applied to the music before ducking")
    s.add_argument("--threshold", type=float, default=0.03)
    s.add_argument("--ratio", type=float, default=4)
    s.add_argument("--attack", type=float, default=40)
    s.add_argument("--release", type=float, default=500)
    s.add_argument("--carve", type=float, default=0.0, metavar="DB", help="also dip the music around 1.7 kHz by DB while the key sounds")
    s.add_argument("--stem", action="store_true", help="write the ducked music alone (its own length), not the mix")
    s.set_defaults(fn=cmd_duck)

    s = sub.add_parser("mix", help="layer stems with gain, offset and pan into one file")
    s.add_argument("files", nargs="+")
    s.add_argument("--out", required=True)
    s.add_argument("--gains", help="dB per file, comma separated (default 0)")
    s.add_argument("--offsets", help="seconds per file; positive starts it later, negative trims its head")
    s.add_argument("--pans", help="-1 left .. 0 centre .. 1 right, per file")
    s.add_argument("--length", default="longest", help="longest, first, or seconds")
    s.add_argument("--stems", help="also write each aligned, processed layer to this folder")
    s.add_argument("--rate", type=int, default=48000)
    s.add_argument("--no-limit", action="store_true", help="keep the sum even if it peaks above -1 dBFS")
    s.add_argument("--shelves", help="high-shelf dB per file (negative darkens a background part), comma separated")
    s.add_argument("--shelf-hz", type=float, default=3000, help="corner of --shelves (default 3000)")
    s.add_argument("--automate", action="append", help="gain envelope for one file: FILE:SECONDS=DB,SECONDS=DB (1-based file number; repeat per file)")
    s.add_argument("--pan-keys", action="append", help="moving pan for one file: FILE:SECONDS=PAN,SECONDS=PAN (-1..1, linear between keys, held outside them; replaces --pans for that file)")
    s.set_defaults(fn=cmd_mix)

    s = sub.add_parser("analyze", help="tempo, key, tuning, repetition and sections (librosa)")
    s.add_argument("files", nargs="+", help="with several files, each after the first also reports its tuning gap from the first")
    s.add_argument("--sections", nargs="?", const="0", help="also find section boundaries: alone for an automatic count, a number, or the tags joined by | to name them")
    s.add_argument("--bpm", type=float, help="expected tempo: librosa's start_bpm, a prior that fights doubled or halved readings")
    s.set_defaults(fn=cmd_analyze)

    s = sub.add_parser("fatigue", help="music fraction and plays per hour for track lengths with seeded rests")
    s.add_argument("tracks", nargs="+")
    s.add_argument("--session", type=float, default=3600.0)
    s.add_argument("--gap", default="0", help="MIN,MAX seconds")
    s.add_argument("--seed", type=int, default=7)
    s.add_argument("--runs", type=int, default=200)
    s.set_defaults(fn=cmd_fatigue)

    s = sub.add_parser("pulse", help="is there a beat? onsets, IOI spread, autocorrelation, grid fit (stdlib)")
    s.add_argument("files", nargs="+")
    s.add_argument("--threshold", choices=["global", "adaptive"], default="global",
                   help="adaptive: a moving-median onset threshold, for tracks whose level changes (a quiet intro, a build)")
    s.set_defaults(fn=cmd_pulse)

    s = sub.add_parser("groove", help="drum microtiming: ms offsets of kick, snare and hat hits per step of the bar, swing (stdlib)")
    s.add_argument("file")
    s.add_argument("--bpm", type=float, required=True, help="the tempo (from pulse or analyze); the grid is then fitted to the hits")
    s.add_argument("--steps", type=int, default=16, help="steps in a bar")
    s.add_argument("--beats", type=int, default=4, help="beats in a bar")
    s.add_argument("--anchor", default="low", help="band the grid is fitted to: low (kick), mid (snare), high (hats)")
    s.add_argument("--first-beat", type=float, help="seconds: a downbeat; fits the grid through it and numbers steps from it")
    s.add_argument("--no-bands", action="store_true", help="one band, the whole signal")
    s.add_argument("--max-share", type=float, default=0.25, help="a hit further than this share of a step from it is off grid")
    s.set_defaults(fn=cmd_groove)

    s = sub.add_parser("envelopes", help="per-frame band energies, 200 ms loudness, onsets, beats and chroma for visuals (stdlib)")
    s.add_argument("file")
    s.add_argument("--fps", type=int, default=30)
    s.add_argument("--bands", default="critical", help="'critical' (Bark edges) or a number of log-spaced bands")
    s.add_argument("--json", help="write the envelopes here; without it they are printed")
    s.add_argument("--rate", type=int, default=22050, help="analysis sample rate (sub-bass runs at a quarter of it)")
    s.add_argument("--allow-mp3", action="store_true", help="measure an MP3 anyway (refused by default)")
    s.set_defaults(fn=cmd_envelopes)

    s = sub.add_parser("stemcheck", help="do separated stems add back up to the mix? residual overall and per band, stem shares, pairwise bleed")
    s.add_argument("mix")
    s.add_argument("stems", nargs="+")
    s.add_argument("--residual", type=float, default=STEMCHECK_RESIDUAL_DB, help="flag a residual (mix minus the stems' sum) above this many dB of the mix")
    s.add_argument("--bleed", type=float, default=STEMCHECK_BLEED, help="flag a pair whose energy envelopes correlate above this")
    s.add_argument("--rate", type=int, default=44100, help="common sample rate every file is resampled to")
    s.add_argument("--json", help="also write the report here")
    s.set_defaults(fn=cmd_stemcheck)

    s = sub.add_parser("curve", help="rank takes against a target loudness shape (film cues)")
    s.add_argument("files", nargs="+")
    s.add_argument("--shape", required=True, help="time:lufs points, e.g. 0:-30,20:-18,50%%:-14,end:-24 (seconds, percent of the take, or end)")
    s.add_argument("--absolute", action="store_true", help="score the level too, not just the shape")
    s.set_defaults(fn=cmd_curve)

    s = sub.add_parser("answer", help="does a part answer the lead? its level in the lead's rests vs under its notes")
    s.add_argument("part")
    s.add_argument("--lead", required=True)
    s.add_argument("--below", type=float, default=30.0, help="the lead counts as playing within this many dB of its loud frames")
    s.set_defaults(fn=cmd_answer)

    s = sub.add_parser("mixcheck", help="band balance, peak-to-loudness, loudness contour, stereo and low-end mono, with flags")
    s.add_argument("files", nargs="+")
    s.add_argument("--lowest", help="lowest note the brief's instruments play (C4 for a flute solo): flags energy under it")
    s.set_defaults(fn=cmd_mixcheck)

    s = sub.add_parser("compare", help="mixcheck a take beside a reference, with the differences")
    s.add_argument("take")
    s.add_argument("ref")
    s.add_argument("--lowest")
    s.set_defaults(fn=cmd_compare)

    s = sub.add_parser("preview", help="loudness-matched copies of takes for fair listening")
    s.add_argument("files", nargs="+")
    s.add_argument("--out", required=True, help="folder for the copies")
    s.add_argument("--lufs", type=float, default=-16.0, help="matched level (lowered when a copy would peak over -1 dBTP)")
    s.add_argument("--as", dest="as_", choices=sorted(PREVIEW_AS), default="normal",
                   help="phone: mono, 300 Hz-6 kHz; quiet: 20 dB down (the low-level check)")
    s.add_argument("--blind", action="store_true", help="name the copies take_A, take_B ... in a shuffled order; the key goes to a file")
    s.add_argument("--seed", type=int, help="shuffle seed for --blind")
    s.set_defaults(fn=cmd_preview)

    s = sub.add_parser("monobass", help="fold the lows under a crossover to mono, leave the rest")
    s.add_argument("input")
    s.add_argument("--out", required=True)
    s.add_argument("--hz", type=float, default=160.0, help="crossover; the lows are fully mono about an octave under it (200 for a mono low end to 120 Hz)")
    s.set_defaults(fn=cmd_monobass)

    s = sub.add_parser("reverb", help="synthesised seeded-noise room (no recorded impulse needed), convolved under the dry signal")
    s.add_argument("input")
    s.add_argument("--out", required=True)
    s.add_argument("--seconds", type=float, default=2.5, help="impulse length; the tail is padded on")
    s.add_argument("--power", type=float, default=2.2, help="decay (1 - t/T)^p; higher dies sooner")
    s.add_argument("--wet", type=float, default=0.2, help="wet share 0-1 (0.1-0.25 sits behind a mix)")
    s.add_argument("--seed", type=int, default=7, help="the same seed is the same room")
    s.add_argument("--ir-out", help="also keep the impulse WAV here")
    s.set_defaults(fn=cmd_reverb)

    def score_opts(s):
        s.add_argument("--bpm", type=float, help="tempo in quarter notes a minute (overrides the score's)")
        s.add_argument("--program", help="General MIDI instrument for every part: a number 0-127 or a name (flute, guitar, piano)")
        s.add_argument("--transpose", type=int, default=0, help="semitones up (negative for down)")
        s.add_argument("--chords", action="store_true", help="play ABC chord symbols (\"Am\" \"G7\") as a block-chord part")
        s.add_argument("--tuning", help="tab tuning: guitar, dropd, dadgad, openg, bass, bass5, guitar7, ukulele, or pitches low to high (E2,A2,D3,G3,B3,E4)")
        s.add_argument("--tab-step", type=float, help="beats per tab column (default: the usual gap between notes is an eighth note)")
        s.add_argument("--tune", help="which X: tune of a multi-tune ABC file (default the first)")
        s.add_argument("--root-chords", action="store_true",
                       help="play every chord in root position (default: each chord after the first takes the inversion nearest the last)")

    s = sub.add_parser("render", help="notation to audio: ABC, ASCII tab, MusicXML or MIDI -> MIDI + WAV/FLAC")
    s.add_argument("score")
    s.add_argument("--out", help="audio file to write (.wav, .flac, .mp3, .ogg)")
    s.add_argument("--midi", help="where to write the MIDI (default beside --out)")
    s.add_argument("--synth", choices=["auto", "fluidsynth", "builtin"], default="auto")
    s.add_argument("--sf2", help="SoundFont for FluidSynth (or MUSICWRIGHT_SOUNDFONT, or soundfont in the studio config.json)")
    s.add_argument("--gain", type=float, default=1.0, help="FluidSynth gain (its default 0.2 renders quietly)")
    s.add_argument("--tail", type=float, default=1.0, help="seconds of silence added after a FluidSynth render for reverb to ring")
    s.add_argument("--slide-engine", choices=["midi", "string"], default="midi",
                   help="tab slides (/ \\ s) and vibrato (~): midi = pitch-bend glide in the SoundFont (bend range set to +-12); "
                        "string = a plucked-string model that glides (always used by the built-in synth)")
    s.add_argument("--check", action="store_true", help="only read the score and report bars, notes and problems")
    s.add_argument("--roll", help="with --check: also write a piano-roll PNG here for a vision check")
    s.add_argument("--mp4", help="also write an H.264+AAC MP4 whose piano-roll video lights each note, drum and chord as it sounds (avclip.py)")
    s.add_argument("--title", help="title drawn on the --mp4 video")
    s.add_argument("--twice", action="store_true", help="determinism check: render the built-in synth twice and compare sha256")
    score_opts(s)
    s.set_defaults(fn=cmd_render)

    s = sub.add_parser("spread", help="expressive range over several scores (e.g. procwright seeds): notes, density, span, pitch classes, samey flag")
    s.add_argument("scores", nargs="+")
    score_opts(s)
    s.set_defaults(fn=cmd_spread)

    s = sub.add_parser("arrange", help="short part list + chords -> a .mws score with preset parts (kick, shaker, pad, lead...)")
    s.add_argument("--parts", required=True, help="comma list of presets: drums kick snare brush rim clap hat openhat shaker ride tom; "
                   "pitched pad lead bass keys piano strings harp bells flute pluck organ")
    s.add_argument("--chords", default="", help="one chord a bar, cycled, e.g. 'Am F C G'")
    s.add_argument("--bars", type=int, default=4)
    s.add_argument("--bpm", type=float, default=96)
    s.add_argument("--meter", default="4/4")
    s.add_argument("--title")
    s.add_argument("--out", required=True, help="the .mws file to write")
    s.set_defaults(fn=cmd_arrange)

    s = sub.add_parser("carry", help="a short played melody (3-16 notes) -> the piece it opens: enter pass, self-joining loop, lead-in under the sound effect")
    s.add_argument("melody", nargs="?", help="a .melody.json file (sfxwright: sfx.py melody)")
    s.add_argument("--play", help="the tune itself instead: pitch:beats, e.g. 'A4:1 E4 G4:2'")
    s.add_argument("--tonic", default="D4", help="with --play")
    s.add_argument("--mode", default="dorian", choices=["dorian", "major", "mixolydian", "minor", "phrygian", "lydian"], help="with --play")
    s.add_argument("--bpm", type=float, default=96, help="with --play")
    s.add_argument("--meter", type=int, default=4, choices=[3, 4], help="with --play: beats in a bar")
    s.add_argument("--instrument", default="ocarina", choices=["ocarina", "flute", "panpipe", "horn", "harp", "musicbox", "crystal"], help="with --play")
    s.add_argument("--shape", default="loop", choices=["loop", "stop"], help="loop = ends open and joins itself; stop = ends on the home major chord")
    s.add_argument("--sections", type=int, default=4, choices=[1, 2, 3, 4, 5, 6, 7, 8], help="passes of the tune: plain, moving, full, thin, and round again")
    s.add_argument("--seed", type=int, default=1, help="another answer phrase and other chords")
    s.add_argument("--synth", choices=["auto", "fluidsynth", "builtin"], default="auto")
    s.add_argument("--sf2", help="SoundFont for FluidSynth")
    s.add_argument("--lufs", type=float, default=-18.0, help="level of the music")
    s.add_argument("--sfx-over", type=float, default=2.0, dest="sfx_over", help="demo: dB the tune and its effect sit above the music")
    s.add_argument("--name")
    s.add_argument("--title")
    s.add_argument("--check", action="store_true", help="write only the score and its readings, no audio")
    s.add_argument("--out", required=True, help="folder")
    s.set_defaults(fn=cmd_carry)

    s = sub.add_parser("notate", help="convert between notations: ABC, MusicXML, MIDI, ASCII tab")
    s.add_argument("score")
    s.add_argument("--out", required=True, help=".abc, .musicxml, .mid or .txt (tab)")
    s.add_argument("--to", choices=["abc", "musicxml", "midi", "tab"])
    s.add_argument("--grid", type=int, choices=[2, 4], default=4, help="steps a beat when snapping MIDI or tab to notation (4 = sixteenths)")
    s.add_argument("--max-fret", type=int, default=15)
    score_opts(s)
    s.set_defaults(fn=cmd_notate)

    s = sub.add_parser("transcribe", help="audio to notation: one instrument (librosa pyin) or polyphonic (basic-pitch) -> MIDI, ABC, MusicXML, tab")
    s.add_argument("audio")
    s.add_argument("--out", required=True, help="the MIDI file to write")
    s.add_argument("--to", help="also write these beside it, comma separated: abc,musicxml,tab")
    s.add_argument("--engine", choices=["pyin", "basic-pitch"], default="pyin")
    s.add_argument("--bpm", type=float, help="tempo to notate against (default: estimated)")
    s.add_argument("--meter", help="time signature for the notation, such as 4/4 or 3/4")
    s.add_argument("--lowest", default="C2", help="lowest note to keep, such as E2 for guitar or C4 for flute (narrower is better)")
    s.add_argument("--highest", default="C7", help="highest note to keep, such as A5 for a wooden flute")
    s.add_argument("--gate", type=float, default=35.0, help="drop notes more than this many dB under the recording's loud passages")
    s.add_argument("--program", help="General MIDI instrument for the MIDI (default flute for pyin)")
    s.add_argument("--tuning", help="tuning for --to tab (default guitar)")
    s.add_argument("--grid", type=int, choices=[2, 4], default=4)
    s.set_defaults(fn=cmd_transcribe)

    s = sub.add_parser("verdict", help="record a listener's verdict on a take")
    s.add_argument("take", help="take file or take name")
    s.add_argument("verdict", choices=["keep", "reject", "maybe"])
    s.add_argument("--note")
    s.add_argument("--by", default="listener")
    s.set_defaults(fn=cmd_verdict)

    s = sub.add_parser("ledger", help="list takes, recipes and verdicts")
    s.add_argument("dir", nargs="?", default=".")
    s.set_defaults(fn=cmd_ledger)

    s = sub.add_parser("slots", help="sound slots with candidate takes: which a person picked, which wait; --ship copies picks to out/")
    s.add_argument("dir", nargs="?", default=".")
    s.add_argument("--ship", action="store_true", help="copy each picked take to out/<slot>; fails while any slot waits")
    s.set_defaults(fn=cmd_slots)

    s = sub.add_parser("note", help="append to the studio notes")
    s.add_argument("kind", choices=sorted(NOTE_FILES))
    s.add_argument("text")
    s.add_argument("--source")
    s.set_defaults(fn=cmd_note)
    return ap


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (OSError, ValueError):
            pass
    a = build_parser().parse_args(argv)
    try:
        res = a.fn(a)
        out(res)
        return 0 if res.get("ok", True) else 1
    except (MwError, cq.QueueError, notation.NotationError, OSError, ValueError, KeyError, urllib.error.URLError) as e:
        out({"ok": False, "command": a.cmd, "error": f"{type(e).__name__}: {e}" if not isinstance(e, (MwError, cq.QueueError, notation.NotationError)) else str(e)})
        return 1


if __name__ == "__main__":
    sys.exit(main())
