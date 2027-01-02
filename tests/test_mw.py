"""Tests for skills/musicwright/scripts/mw.py (stdlib unittest, Python 3.9+).

Run from the repository root: python tests/test_mw.py
Synthetic audio (sine tones, a click track at a known tempo, a file with trailing silence, a clipped file, a
hard-cut tone, a short video) is made with ffmpeg in a temporary folder and every command is run on it. Tests
that need ffmpeg skip when ffmpeg or ffprobe is not on PATH (set MUSICWRIGHT_REQUIRE_FFMPEG=1 to fail instead,
as CI does). `analyze` checks its soft failure when librosa is missing and runs for real when it is installed
(MUSICWRIGHT_REQUIRE_LIBROSA=1 makes a missing librosa a failure). Nothing touches the network: ComfyUI and
ACE-Step hosts point at an unused localhost port, and `gen` runs only with --dry-run.
"""
import argparse
import contextlib
import io
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from array import array
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "skills", "musicwright", "scripts"))
import mw  # noqa: E402

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
REQUIRE_FFMPEG = os.environ.get("MUSICWRIGHT_REQUIRE_FFMPEG") == "1"
REQUIRE_LIBROSA = os.environ.get("MUSICWRIGHT_REQUIRE_LIBROSA") == "1"
NEEDS_FFMPEG = unittest.skipUnless(HAVE_FFMPEG or REQUIRE_FFMPEG, "ffmpeg and ffprobe not on PATH (install ffmpeg to run the audio tests)")
RATE = 48000
TMP = None
FX = {}
_saved_env = {}


def unused_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def run(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = mw.main([str(a) for a in argv])
    text = buf.getvalue()
    return code, json.loads(text)


def ff(*args):
    p = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + [str(a) for a in args],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + p.stderr[-800:])


def lavfi(src, dst, af=None, extra=()):
    ff("-f", "lavfi", "-i", src, *(["-af", af] if af else []), *extra, "-c:a", "pcm_s16le", dst)
    return str(dst)


def wav_seconds(path):
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def mean_volume(path, start, end, af=""):
    """Mean volume in dB of [start, end) of a file, after an optional filter chain."""
    chain = f"atrim=start={start}:end={end}" + ("," + af if af else "") + ",volumedetect"
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", chain, "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"mean_volume:\s+(-?[\d.]+|-inf) dB", p.stderr)
    return float(m.group(1)) if m and m.group(1) != "-inf" else -200.0


def frames_of(path):
    """Sample frames in a file, counted by decoding it."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-f", "s16le", "-"], capture_output=True)
    return len(p.stdout) // 2


def tags(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags:stream_tags", "-of", "json", str(path)],
                       capture_output=True, text=True)
    d = json.loads(p.stdout or "{}")
    t = dict((d.get("format") or {}).get("tags") or {})
    for st in d.get("streams") or []:
        t.update(st.get("tags") or {})
    return {k.upper(): v for k, v in t.items()}


def setUpModule():
    global TMP
    TMP = Path(tempfile.mkdtemp(prefix="mw_test_"))
    port = unused_port()
    for k, v in {"MUSICWRIGHT_COMFYUI": f"http://127.0.0.1:{port}", "MUSICWRIGHT_ACESTEP": f"http://127.0.0.1:{port}",
                 "MUSICWRIGHT_HOME": str(TMP / "studio"), "MUSICWRIGHT_FFMPEG": None}.items():
        _saved_env[k] = os.environ.get(k)
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    if not HAVE_FFMPEG:
        if REQUIRE_FFMPEG:
            raise RuntimeError("MUSICWRIGHT_REQUIRE_FFMPEG=1 but ffmpeg or ffprobe is not on PATH")
        print("ffmpeg not found: skipping the audio tests (doctor, new, gen --dry-run, verdict, ledger and note still run)", file=sys.stderr)
        return
    a = str(TMP / "audio")
    os.makedirs(a)
    # sine at the default amplitude 1/8 (-18.06 dBFS peak), stereo by duplication
    FX["tone"] = lavfi(f"sine=frequency=440:sample_rate={RATE}:duration=10", f"{a}/tone.wav", extra=("-ac", "2"))
    FX["tone220"] = lavfi(f"sine=frequency=220:sample_rate={RATE}:duration=12", f"{a}/tone220.wav", extra=("-ac", "2"))
    FX["tone330"] = lavfi(f"sine=frequency=330:sample_rate={RATE}:duration=6", f"{a}/tone330.wav", extra=("-ac", "2"))
    FX["tone550"] = lavfi(f"sine=frequency=550:sample_rate={RATE}:duration=6", f"{a}/tone550.wav", extra=("-ac", "2"))
    FX["tone660"] = lavfi(f"sine=frequency=660:sample_rate={RATE}:duration=6", f"{a}/tone660.wav", extra=("-ac", "2"))
    # 120 bpm click track: a 10 ms 1 kHz blip every 0.5 s
    FX["clicks"] = lavfi(f"aevalsrc='if(lt(mod(t,0.5),0.01),0.8*sin(2*PI*1000*t),0)':s={RATE}:d=12", f"{a}/clicks.wav")
    # 4 s of tone then 5 s of digital silence
    FX["tail"] = lavfi(f"sine=frequency=440:sample_rate={RATE}:duration=4", f"{a}/tail.wav", af="apad=pad_dur=5")
    # 12 dB too hot: clipped flat at full scale
    FX["clipped"] = lavfi(f"sine=frequency=440:sample_rate={RATE}:duration=4", f"{a}/clipped.wav", af="volume=12")
    # tone cut where the last sample is near a crest and the first is zero: an audible loop seam
    FX["hardcut"] = lavfi(f"sine=frequency=440:sample_rate={RATE}:duration=3", f"{a}/hardcut.wav", af="atrim=end_sample=96027")
    # a 2 s loop that starts on a kick (one a second over a steady bed): a smooth seam with a loud first 50 ms
    FX["kickloop"] = lavfi(f"aevalsrc='0.1*sin(2*PI*220*t)+0.8*exp(-mod(t,1)*30)*sin(2*PI*150*mod(t,1))':s={RATE}:d=2",
                           f"{a}/kickloop.wav")
    # duck fixtures: a 220 Hz bed and a 3 kHz key that is loud from 4 s to 8 s only
    FX["bed"] = lavfi(f"sine=frequency=220:sample_rate={RATE}:duration=10", f"{a}/bed.wav", af="volume=2", extra=("-ac", "2"))
    FX["key"] = lavfi(f"aevalsrc='if(between(t,4,8),0.5*sin(2*PI*3000*t),0)':s={RATE}:d=10", f"{a}/key.wav")
    FX["video"] = f"{a}/clip.mp4"
    ff("-f", "lavfi", "-i", "testsrc=size=160x120:rate=10:duration=10", "-i", FX["key"],
       "-c:v", "mpeg4", "-c:a", "aac", "-shortest", FX["video"])


def tearDownModule():
    for k, v in _saved_env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    if TMP:
        shutil.rmtree(TMP, ignore_errors=True)


class Basics(unittest.TestCase):
    def test_version_matches_plugin_json(self):
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            self.assertEqual(mw.VERSION, json.load(f)["version"])

    def test_doctor_is_ok_with_no_hosts_up(self):
        code, d = run("doctor")
        self.assertEqual(code, 0)
        self.assertTrue(d["ok"])
        self.assertEqual(len(d["comfyui"]), 1)
        self.assertFalse(d["comfyui"][0]["up"])
        self.assertFalse(d["acestep_rest"]["up"])
        self.assertEqual(d["recipes_runnable"], [])
        self.assertEqual(d["studio"], os.environ["MUSICWRIGHT_HOME"])
        if HAVE_FFMPEG:
            self.assertTrue(d["ffmpeg"].startswith("ffmpeg version"))
            self.assertEqual(d["ffmpeg_filters_missing"], [])
            self.assertEqual("ffmpeg_hint" in d, not mw.has_encoder("libvorbis"))
            with mock.patch.object(mw, "has_encoder", lambda name: False):
                self.assertIn("has no libvorbis", run("doctor")[1]["ffmpeg_hint"])
        else:
            self.assertIsNone(d["ffmpeg"])
            self.assertIn("not found", d["ffmpeg_error"])

    def test_doctor_reports_askwright_from_env(self):
        script = Path(tempfile.mkdtemp()) / "ask.py"
        script.write_text("", encoding="utf-8")
        os.environ["MUSICWRIGHT_ASKWRIGHT"] = str(script)
        try:
            code, d = run("doctor")
        finally:
            del os.environ["MUSICWRIGHT_ASKWRIGHT"]
        self.assertEqual(code, 0)
        self.assertEqual(d["askwright"], str(script))

    def test_doctor_host_option_lists_each_host(self):
        p1, p2 = unused_port(), unused_port()
        code, d = run("doctor", "--host", f"http://127.0.0.1:{p1}, http://127.0.0.1:{p2}/")
        self.assertEqual([h["host"] for h in d["comfyui"]], [f"http://127.0.0.1:{p1}", f"http://127.0.0.1:{p2}"])

    def test_hosts_from_studio_config(self):
        home = TMP / "cfgstudio"
        home.mkdir(exist_ok=True)
        (home / "config.json").write_text(json.dumps({"comfyui": ["http://h1:8188/", "http://h2:8000"], "acestep_rest": "http://h3:8001/"}), encoding="utf-8")
        saved = {k: os.environ.pop(k, None) for k in ("MUSICWRIGHT_COMFYUI", "MUSICWRIGHT_ACESTEP")}
        old_home = os.environ["MUSICWRIGHT_HOME"]
        os.environ["MUSICWRIGHT_HOME"] = str(home)
        try:
            self.assertEqual(mw.comfy_hosts(), ["http://h1:8188", "http://h2:8000"])
            self.assertEqual(mw.rest_host(), "http://h3:8001")
            self.assertEqual(mw.comfy_hosts("http://a:1"), ["http://a:1"])
            self.assertEqual(mw.comfy_hosts("127.0.0.1:8199, h4:8188/"), ["http://127.0.0.1:8199", "http://h4:8188"])
            self.assertEqual(mw.rest_host("h5:8001"), "http://h5:8001")
        finally:
            os.environ["MUSICWRIGHT_HOME"] = old_home
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v

    def test_fluidsynth_and_soundfont_from_studio_config(self):
        home = TMP / "cfgsynth"
        home.mkdir(exist_ok=True)
        fs, sf = home / "fluidsynth.exe", home / "gm.sf2"
        fs.write_bytes(b"x")
        sf.write_bytes(b"x")
        (home / "config.json").write_text(json.dumps({"fluidsynth": str(fs), "soundfont": str(sf)}), encoding="utf-8")
        saved = {k: os.environ.pop(k, None) for k in ("MUSICWRIGHT_FLUIDSYNTH", "MUSICWRIGHT_SOUNDFONT")}
        old_home = os.environ["MUSICWRIGHT_HOME"]
        os.environ["MUSICWRIGHT_HOME"] = str(home)
        try:
            self.assertEqual(mw.fluidsynth_bin(), str(fs))
            self.assertEqual(mw.soundfont(), sf)
            os.environ["MUSICWRIGHT_FLUIDSYNTH"] = str(home / "missing.exe")
            self.assertIsNone(mw.fluidsynth_bin())
        finally:
            os.environ["MUSICWRIGHT_HOME"] = old_home
            os.environ.pop("MUSICWRIGHT_FLUIDSYNTH", None)
            for k, v in saved.items():
                if v is not None:
                    os.environ[k] = v

    def test_new_scaffolds_and_refuses_twice(self):
        d = TMP / "proj_new"
        code, r = run("new", d, "--name", "Menu theme", "--use", "game-loop", "--duration", "90")
        self.assertEqual(code, 0)
        for sub in ("takes", "out", "sheets"):
            self.assertTrue((d / sub).is_dir())
        self.assertTrue((d / "brief.md").is_file())
        self.assertTrue((d / "ledger.jsonl").is_file())
        man = json.loads((d / "music.json").read_text(encoding="utf-8"))
        self.assertEqual(man["loudness_preset"], "game-music")
        self.assertEqual(man["duration_s"], 90)
        self.assertTrue(man["ai_generated"])
        self.assertIn("game-music", (d / "brief.md").read_text(encoding="utf-8"))
        code, r = run("new", d, "--name", "again", "--use", "song")
        self.assertEqual(code, 1)
        self.assertFalse(r["ok"])
        self.assertIn("already has music.json", r["error"])

    def test_new_unknown_preset(self):
        d = TMP / "proj_badpreset"
        code, r = run("new", d, "--name", "x", "--use", "song", "--preset", "loud")
        self.assertEqual(code, 1)
        self.assertIn("unknown preset", r["error"])
        self.assertFalse(d.exists())

    def test_new_default_presets_exist(self):
        presets = mw.presets()
        for use in ("game-loop", "game-cue", "film-cue", "listening", "song"):
            code, r = run("new", TMP / ("proj_" + use), "--name", use, "--use", use)
            self.assertIn(r["manifest"]["loudness_preset"], presets)

    def test_sections_to_lyrics(self):
        self.assertEqual(mw.sections_to_lyrics("Intro - soft flute| Verse |"), "[Intro - soft flute]\n\n[Verse]")
        self.assertIsNone(mw.sections_to_lyrics(None))


class NegativeValues(unittest.TestCase):
    """argparse before Python 3.14 takes "-0.2,0.25" for an option and ends with "expected one argument"."""

    def test_lists_that_start_with_a_minus(self):
        a = mw.build_parser().parse_args(["mix", "a.wav", "b.wav", "--out", "c.wav", "--pans", "-0.2,0.25", "--gains", "-3,-6",
                                          "--offsets", "-1,0", "--shelves", "-.5,0"])
        self.assertEqual((a.pans, a.gains, a.offsets, a.shelves), ("-0.2,0.25", "-3,-6", "-1,0", "-.5,0"))
        self.assertEqual(a.files, ["a.wav", "b.wav"])

    def test_an_unknown_option_is_still_refused(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            mw.build_parser().parse_args(["mix", "a.wav", "--out", "c.wav", "--pan", "-0.2", "-x"])
        self.assertEqual(e.exception.code, 2)


class ChildPrograms(unittest.TestCase):
    def test_they_leave_standard_input_alone(self):
        # `while read f; do python mw.py ...`: ffmpeg took the list for key presses, so rows went missing and a q cut a file short with exit code 0
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import mw; "
                "print(repr(mw.run([sys.executable, '-c', 'import sys; print(sys.stdin.read())']).stdout.strip()), repr(sys.stdin.read().strip()))")
        p = subprocess.run([sys.executable, "-c", code, os.path.dirname(mw.__file__)], input="next.wav\n", capture_output=True, text=True)
        self.assertEqual((p.stdout.strip(), p.returncode), ("'' 'next.wav'", 0), p.stderr)

    def test_the_abort_of_ffmpegs_own_vorbis_encoder_says_what_to_do(self):
        p = subprocess.CompletedProcess([], -6, "", "Assertion failed: (l != csub), function floor_encode, file vorbisenc.c, line 816.")
        with mock.patch.object(mw.subprocess, "run", return_value=p), self.assertRaisesRegex(mw.MwError, "Start from the WAV or FLAC"):
            mw.run(["ffmpeg"])


class GenDryRun(unittest.TestCase):
    ACE_NODES = {"UNETLoader", "DualCLIPLoader", "VAELoader", "ModelSamplingAuraFlow", "TextEncodeAceStepAudio1.5",
                 "ConditioningZeroOut", "EmptyAceStep1.5LatentAudio", "KSampler", "VAEDecodeAudio", "SaveAudio"}
    MINIMAX_NODES = {"CLIPLoader", "UNETLoader", "VAELoader", "MiniMaxMusic3TextEncode", "EmptyMiniMaxMusic3LatentAudio",
                     "ConditioningZeroOut", "KSampler", "VAEDecodeAudioTiled", "SaveAudio"}
    SA3_NODES = {"CheckpointLoaderSimple", "CLIPLoader", "CLIPTextEncode", "EmptyLatentAudio", "KSampler", "VAEDecodeAudio", "SaveAudio"}
    YUE2_NODES = {"CheckpointLoaderSimple", "YuE2GenerateABC", "YuE2GenerateMusic", "ConditioningZeroOut", "EmptyYuE2LatentAudio",
                  "KSampler", "VAEDecodeAudio", "SaveAudio", "PreviewAny"}

    def gen(self, recipe, *extra):
        return run("gen", "--recipe", recipe, "--caption", "bright flute over soft strings, 90 bpm", "--duration", "60",
                   "--seeds", "11,22", "--name", "dry take", "--out", TMP / "gen_out", "--dry-run", *extra)

    @staticmethod
    def node(graph, cls):
        return next(n for n in graph.values() if n["class_type"] == cls)

    def check_links(self, graph):
        for nid, n in graph.items():
            for k, v in n["inputs"].items():
                if isinstance(v, list):
                    self.assertIn(v[0], graph, f"node {nid} input {k} links to missing node {v[0]}")

    def test_gen_lora_chains_after_the_unet(self):
        code, d = self.gen("acestep-xl-sft", "--lora", "style_a.safetensors:0.8", "--lora", "style_b.safetensors")
        self.assertEqual(code, 0, d)
        g = d["jobs"][0]["graph"]
        self.check_links(g)
        self.assertEqual(g["lora1"]["inputs"], {"model": ["1", 0], "lora_name": "style_a.safetensors", "strength_model": 0.8})
        self.assertEqual(g["lora2"]["inputs"]["model"], ["lora1", 0])
        self.assertEqual(g["lora2"]["inputs"]["strength_model"], 1.0)
        self.assertEqual(self.node(g, "ModelSamplingAuraFlow")["inputs"]["model"], ["lora2", 0])
        code, d = self.gen("acestep-xl-sft", "--lora", "bad:x")
        self.assertNotEqual(code, 0)

    def test_bundled_turbo_lora_workflow_is_the_documented_graph(self):
        """The API workflow beside style-lora.md is the graph its `mw.py gen` line builds, and both name the turbo
        file as Comfy-Org/ACE-Step-1.5 publishes it (file listing read 2026-12-07; harvest item
        acestep-comfy-workflows, https://huggingface.co/Comfy-Org/ACE-Step-1.5)."""
        ref = Path(ROOT) / "skills" / "musicwright-generate" / "references"
        wf = json.loads((ref / "workflows" / "acestep15-turbo-lora.api.json").read_text(encoding="utf-8"))
        doc = (ref / "style-lora.md").read_text(encoding="utf-8")
        self.check_links(wf)
        unet = self.node(wf, "UNETLoader")["inputs"]["unet_name"]
        self.assertEqual(unet, "acestep_v1.5_turbo.safetensors")
        self.assertIn('--set "{\\"unet\\":\\"%s\\"}"' % unet, doc)
        lora = wf["lora1"]["inputs"]
        code, d = self.gen("acestep-xl-sft", "--set", json.dumps({"unet": unet}), "--steps", "8", "--cfg", "1.0",
                           "--sampler", "euler", "--scheduler", "simple",
                           "--lora", "%s:%s" % (lora["lora_name"], lora["strength_model"]))
        self.assertEqual(code, 0, d)
        g = d["jobs"][0]["graph"]
        self.assertEqual(sorted(n["class_type"] for n in wf.values()), sorted(n["class_type"] for n in g.values()))
        same = {"UNETLoader": ("unet_name", "weight_dtype"), "DualCLIPLoader": ("clip_name1", "clip_name2", "type"),
                "VAELoader": ("vae_name",), "LoraLoaderModelOnly": ("model", "lora_name", "strength_model"),
                "ModelSamplingAuraFlow": ("shift", "model"),
                "KSampler": ("steps", "cfg", "sampler_name", "scheduler", "denoise"),
                "TextEncodeAceStepAudio1.5": ("cfg_scale", "temperature", "top_p", "top_k", "min_p")}
        for cls, fields in same.items():
            for f in fields:
                self.assertEqual(self.node(wf, cls)["inputs"][f], self.node(g, cls)["inputs"][f], "%s.%s" % (cls, f))

    def test_lora_check_matches_keys_and_shapes(self):
        base = self.adapter("lc_unet.safetensors", {"decoder.layers.0.cross_attn.q_proj.weight": [2048, 2048], "encoder.x.weight": [4, 4]})
        q = "lycoris_layers_0_cross_attn_q_proj"
        good = self.adapter("lc_good.safetensors", {q + ".alpha": [], q + ".lokr_w1": [32, 32], q + ".lokr_w2": [64, 64]},
                            meta={"format": "lycoris", "algo": "lokr"})
        code, d = run("lora-check", good, "--unet", base, "--install", TMP / "lc_loras", "--name", "My Style")
        self.assertEqual(code, 0, d)
        self.assertTrue(d["ok"])
        self.assertEqual(d["matched"], 1)
        self.assertTrue(Path(d["installed"]).exists())
        bad = self.adapter("lc_bad.safetensors", {q + ".lokr_w1": [32, 32], q + ".lokr_w2": [80, 64],
                                                  "lycoris_nowhere.lokr_w1": [1, 1], "lycoris_nowhere.lokr_w2": [1, 1]})
        code, d = run("lora-check", bad, "--unet", base)
        self.assertFalse(d["ok"])
        self.assertEqual(d["shape_mismatch_count"], 1)
        self.assertEqual(d["missing_count"], 1)

    def adapter(self, name, tensors, zero=(), meta=None):
        """A small .safetensors file with real bytes: 0x01 everywhere, zeros for the tensors named in zero."""
        import math
        import struct
        h, data = {"__metadata__": meta} if meta else {}, b""
        for k, shp in tensors.items():
            n = 2 * math.prod(shp)
            h[k] = {"dtype": "BF16", "shape": shp, "data_offsets": [len(data), len(data) + n]}
            data += (b"\0" if k in zero else b"\1") * n
        b = json.dumps(h).encode()
        p = TMP / name
        p.write_bytes(struct.pack("<Q", len(b)) + b + data)
        return p

    def test_lora_check_reads_split_lokr_loha_and_peft_shapes(self):
        """Public adapters keep a factor as two matrices and PEFT keys end in lora_A.weight; before 2026-12-22 the first
        kind passed on any model size and the second was never matched (harvest item sion971-ace-step-studio)."""
        small = self.adapter("lc2_2b.safetensors", {"decoder.layers.0.self_attn.q_proj.weight": [32, 32],
                                                    "decoder.proj_in.1.weight": [32, 6, 2]})
        xl = self.adapter("lc2_xl.safetensors", {"decoder.layers.0.self_attn.q_proj.weight": [40, 40],
                                                 "decoder.proj_in.1.weight": [40, 6, 2]})
        q, conv, peft = "lycoris_layers_0_self_attn_q_proj", "lycoris_proj_in_1", "base_model.model.layers.0.self_attn.q_proj"
        kinds = {
            "lokr": {q + ".alpha": [], q + ".lokr_w1": [4, 4], q + ".lokr_w2_a": [8, 2], q + ".lokr_w2_b": [2, 8],
                     conv + ".lokr_w1": [4, 4], conv + ".lokr_w2_a": [8, 2], conv + ".lokr_w2_b": [2, 3]},
            "loha": {q + ".hada_w1_a": [32, 2], q + ".hada_w1_b": [2, 32], q + ".hada_w2_a": [32, 2], q + ".hada_w2_b": [2, 32]},
            "peft": {peft + ".lora_A.weight": [2, 32], peft + ".lora_B.weight": [32, 2]},
            "ai-toolkit": {k.replace("base_model.model.", "diffusion_model.decoder."): v for k, v in
                           ((peft + ".lora_A.weight", [2, 32]), (peft + ".lora_B.weight", [32, 2]))},
            "kohya": {peft + ".alpha": [], peft + ".lora_down.weight": [2, 32], peft + ".lora_up.weight": [32, 2]},
        }
        for kind, tensors in kinds.items():
            with self.subTest(kind=kind):
                f = self.adapter(f"lc2_{kind}.safetensors", tensors)
                code, d = run("lora-check", f, "--unet", small)
                self.assertEqual(code, 0, d)
                self.assertEqual((d["ok"], d["matched"], d["modules"]), (True, 2 if kind == "lokr" else 1, d["matched"]), d)
                self.assertEqual((d["shape_unchecked_count"], d["zero_count"]), (0, 0), d)
                code, d = run("lora-check", f, "--unet", xl, "--install", TMP / "lc2_loras")
                self.assertFalse(d["ok"])
                self.assertEqual(d["shape_mismatch_count"], 2 if kind == "lokr" else 1, d)
                self.assertIsNone(d["installed"])
        for prefix in ("base_model.model.base_model.model.", "base_model.model.decoder."):
            odd = self.adapter("lc2_odd.safetensors", {k.replace("base_model.model.", prefix): v for k, v in kinds["peft"].items()})
            code, d = run("lora-check", odd, "--unet", small)
            self.assertFalse(d["ok"])
            self.assertIn("rename each key", d["hint"])

    def test_lora_check_counts_adapters_that_hold_only_zeros(self):
        base = self.adapter("lc3_unet.safetensors", {"decoder.layers.0.self_attn.q_proj.weight": [32, 32],
                                                     "decoder.layers.0.mlp.up_proj.weight": [32, 32]})
        t = {f"lycoris_layers_0_{m}.{p}": s for m in ("self_attn_q_proj", "mlp_up_proj")
             for p, s in (("lokr_w1", [4, 4]), ("lokr_w2_a", [8, 2]), ("lokr_w2_b", [2, 8]))}
        part = self.adapter("lc3_part.safetensors", t, zero=("lycoris_layers_0_mlp_up_proj.lokr_w2_b",))
        code, d = run("lora-check", part, "--unet", base)
        self.assertTrue(d["ok"], d)
        self.assertEqual((d["matched"], d["zero_count"], d["zero"]), (2, 1, ["lycoris_layers_0_mlp_up_proj"]))
        self.assertEqual(d["active_layers"], {"self_attn.q_proj": 1})
        dead = self.adapter("lc3_dead.safetensors", t, zero=[k for k in t if k.endswith("w2_b")])
        code, d = run("lora-check", dead, "--unet", base, "--install", TMP / "lc3_loras")
        self.assertFalse(d["ok"])
        self.assertIsNone(d["installed"])
        self.assertIn("only zeros", d["hint"])
        code, d = run("lora-check", self.adapter("lc3_empty.safetensors", {}), "--unet", base)
        self.assertFalse(d["ok"], d)

    def test_lora_check_refuses_adapters_comfyui_cannot_apply(self):
        """Each case passed, or ended in a traceback, before 2026-12-22 (harvest item sion971-ace-step-studio)."""
        base = self.adapter("lc4_unet.safetensors", {"decoder.layers.0.self_attn.q_proj.weight": [32, 32],
                                                     "decoder.layers.0.mlp.up_proj.weight": [32, 32], "decoder.norm_out.weight": [32]})
        p, q = "base_model.model.layers.0.self_attn.q_proj", "lycoris_layers_0_self_attn_q_proj"
        up, down, mlp = p + ".lora_B.weight", p + ".lora_A.weight", "base_model.model.layers.0.mlp.up_proj"
        good = {down: [2, 32], up: [32, 2]}
        lokr = {q + ".lokr_w1": [4, 4], q + ".lokr_w2": [8, 8]}
        half = {q + ".hada_w1_a": [32, 2], q + ".hada_w1_b": [2, 32]}
        ok = {"peft": good, "lokr": lokr, "default": {k.replace(".weight", ".default.weight"): v for k, v in good.items()},
              "dora": {**good, p + ".dora_scale": [32, 1]}, "diff": {p + ".diff": [32, 32]}, "norm": {"base_model.model.norm_out.diff": [32]}}
        broken = {"only down": {down: [2, 32]}, "only up": {up: [32, 2]}, "good and half": {**good, mlp + ".lora_A.weight": [2, 32]},
                  "ranks": {down: [2, 32], up: [32, 3]}, "rank 0": {down: [0, 32], up: [32, 0]}, "alpha": {q + ".alpha": []},
                  "two spellings": {down: [2, 32], p + ".lora_up.weight": [32, 2]},
                  "two kinds": {**lokr, q + ".lora_A.weight": [2, 40], q + ".lora_B.weight": [40, 2]},
                  "lokr w1": {q + ".lokr_w1": [4, 4]}, "lokr w2_a": {q + ".lokr_w1": [4, 4], q + ".lokr_w2_a": [8, 2]},
                  "loha half": half, "loha sizes": {**half, q + ".hada_w2_a": [40, 2], q + ".hada_w2_b": [2, 40]},
                  "unknown": {p + ".banana": [32, 32]}}
        for name, tensors in {**ok, **broken}.items():
            with self.subTest(case=name):
                f = self.adapter("lc4.safetensors", tensors)
                code, d = run("lora-check", f, "--unet", base, "--install", TMP / "lc4_loras")
                self.assertEqual((code, d["ok"], d["broken_count"]), (0, True, 0) if name in ok else (1, False, 1), d)
                self.assertEqual(bool(d["installed"]), name in ok, d)
                self.assertEqual(sum(d["active_layers"].values()), 1 if name in ok or name == "good and half" else 0, d)
        d = run("lora-check", self.adapter("lc4.safetensors", {p + ".diff": [40, 40]}), "--unet", base)[1]
        self.assertEqual((d["ok"], d["shape_mismatch_count"]), (False, 1), d)
        d = run("lora-check", self.adapter("lc4.safetensors", {p + ".diff": [32, 32]}, zero=(p + ".diff",)), "--unet", base)[1]
        self.assertEqual((d["ok"], d["zero_count"]), (False, 1), d)
        whole = [self.adapter(f"lc4_{i}.safetensors", t).read_bytes() for i, t in enumerate((good, lokr))]
        cut = [w[:-1] for w in whole] + [w[:-w.count(1) // 2] for w in whole] + [whole[0].rstrip(b"\1")]
        head = lambda text: len(text).to_bytes(8, "little") + text
        junk = [b"", b"abcd", head(b"[]"), head(b'{"a.b":1}'), head(b'{"a.b":{"shape":[1]}}'), (2 ** 62).to_bytes(8, "little") + b"{}"]
        for i, raw in enumerate(cut + junk):
            with self.subTest(file=i):
                (TMP / "lc4.safetensors").write_bytes(raw)
                code, d = run("lora-check", TMP / "lc4.safetensors", "--unet", base, "--install", TMP / "lc4_junk")
                self.assertEqual((code, d["ok"]), (1, False), d)
                self.assertTrue(d["error"])
        self.assertFalse((TMP / "lc4_junk").exists())

    def test_every_recipe_dry_runs(self):
        for name, r in mw.recipes().items():
            with self.subTest(recipe=name):
                code, d = self.gen(name, *(("--lyrics", "[Verse] la") if r.get("graph") == "yue2" else ()))
                self.assertEqual(code, 0, d)
                self.assertTrue(d["dry_run"])
                self.assertEqual([j["seed"] for j in d["jobs"]], [11, 22])
                if r["route"] == "comfy":
                    self.assertEqual(d["host"], os.environ["MUSICWRIGHT_COMFYUI"])
                    for j in d["jobs"]:
                        g = j["graph"]
                        self.check_links(g)
                        want = {"acestep15": self.ACE_NODES, "acestep-sft-pack": self.SFT_PACK_NODES, "minimax3": self.MINIMAX_NODES,
                                "stableaudio3": self.SA3_NODES, "yue2": self.YUE2_NODES}[r["graph"]]
                        self.assertEqual({n["class_type"] for n in g.values()}, want)
                        if r["graph"] == "acestep-sft-pack":
                            self.assertEqual(self.node(g, "AceStepSFTSaveAudio")["inputs"]["filename_prefix"], f"musicwright/dry_take_s{j['seed']}")
                            continue
                        ks = self.node(g, "KSampler")["inputs"]
                        self.assertEqual(ks["seed"], j["seed"])
                        for k_graph, k_recipe in (("cfg", "cfg"), ("steps", "steps"), ("sampler_name", "sampler"), ("scheduler", "scheduler")):
                            self.assertEqual(ks[k_graph], r["params"][k_recipe])
                        if "unet" in r["params"]:
                            self.assertEqual(self.node(g, "UNETLoader")["inputs"]["unet_name"], r["params"]["unet"])
                        else:
                            self.assertEqual(self.node(g, "CheckpointLoaderSimple")["inputs"]["ckpt_name"], r["params"]["checkpoint"])
                        self.assertEqual(self.node(g, "SaveAudio")["inputs"]["filename_prefix"], f"musicwright/dry_take_s{j['seed']}")
                    self.assertEqual({k: d["params"][k] for k in r["params"]}, r["params"])
                else:
                    self.assertEqual(d["host"], os.environ["MUSICWRIGHT_ACESTEP"])
                    for j in d["jobs"]:
                        p = j["payload"]
                        self.assertEqual(p["audio_duration"], 60)
                        self.assertEqual(p["seed"], j["seed"])
                        self.assertFalse(p["use_random_seed"])
                        self.assertEqual(p["prompt"], "bright flute over soft strings, 90 bpm")
                        self.assertEqual(p["lyrics"], "[instrumental]")
                        self.assertEqual(p["audio_format"], r["params"].get("format", "wav"))
                        self.assertEqual(p["thinking"], r["params"].get("thinking", True))
                        self.assertNotIn("bpm", p)

    def test_acestep_graph_params_and_overrides(self):
        code, d = self.gen("acestep-xl-sft", "--bpm", "100", "--key", "D minor", "--cfg", "3.5", "--shift", "2.5",
                           "--planner", "planner.safetensors", "--set", '{"steps": 20, "temperature": 0.7}',
                           "--sections", "Intro - flute|Outro")
        g = d["jobs"][0]["graph"]
        te = self.node(g, "TextEncodeAceStepAudio1.5")["inputs"]
        self.assertEqual(te["tags"], "bright flute over soft strings, 90 bpm")
        self.assertEqual(te["lyrics"], "[Intro - flute]\n\n[Outro]")
        self.assertEqual((te["bpm"], te["keyscale"], te["duration"], te["temperature"]), (100, "D minor", 60.0, 0.7))
        self.assertEqual(te["seed"], 11)
        ks = self.node(g, "KSampler")["inputs"]
        self.assertEqual((ks["cfg"], ks["steps"]), (3.5, 20))
        self.assertEqual(self.node(g, "ModelSamplingAuraFlow")["inputs"]["shift"], 2.5)
        self.assertEqual(self.node(g, "DualCLIPLoader")["inputs"]["clip_name2"], "planner.safetensors")
        self.assertEqual(self.node(g, "EmptyAceStep1.5LatentAudio")["inputs"]["seconds"], 60.0)
        self.assertEqual(d["params"]["cfg"], 3.5)

    SFT_PACK_NODES = {"AceStepSFTModelLoader", "AceStepSFTTextEncode", "AceStepSFTGenerate", "AceStepSFTSaveAudio"}

    def test_sft_pack_graph(self):
        code, d = self.gen("acestep-xl-sft-pack", "--bpm", "96", "--key", "D major", "--set", '{"steps": 20}')
        self.assertEqual(code, 0)
        g = d["jobs"][0]["graph"]
        self.check_links(g)
        te = self.node(g, "AceStepSFTTextEncode")["inputs"]
        self.assertEqual((te["bpm"], te["keyscale"], te["duration"], te["instrumental"]), (96, "D major", 60.0, True))
        gen = self.node(g, "AceStepSFTGenerate")["inputs"]
        self.assertEqual((gen["cfg"], gen["steps"], gen["guidance_mode"], gen["seed"]), (7.0, 20, "apg", 11))
        code, r = self.gen("acestep-xl-sft-pack", "--task", "repaint", "--src", __file__)
        self.assertEqual(code, 1)

    def test_sft_pack_needs_its_node(self):
        with self.assertRaises(mw.MwError) as e:
            mw.need_pack_node("http://127.0.0.1:9", "AceStepSFTGenerate", "the pack")
        self.assertIn("no AceStepSFTGenerate node", str(e.exception))

    def test_instrumental_default_and_files(self):
        cap = TMP / "caption.txt"
        cap.write_text("  calm harp\n", encoding="utf-8")
        lyr = TMP / "lyrics.txt"
        lyr.write_text("[Verse]\nla la\n", encoding="utf-8")
        code, d = run("gen", "--recipe", "acestep-xl-sft", "--caption-file", cap, "--lyrics-file", lyr, "--seeds", "5",
                      "--out", TMP / "gen_out", "--dry-run")
        te = self.node(d["jobs"][0]["graph"], "TextEncodeAceStepAudio1.5")["inputs"]
        self.assertEqual((te["tags"], te["lyrics"]), ("calm harp", "[Verse]\nla la\n"))
        code, d = run("gen", "--caption", "x", "--seeds", "5", "--out", TMP / "gen_out", "--dry-run")
        self.assertEqual(self.node(d["jobs"][0]["graph"], "TextEncodeAceStepAudio1.5")["inputs"]["lyrics"], "[Instrumental]")

    def test_comfy_says_what_it_filled_or_ignored(self):
        code, d = run("gen", "--caption", "x", "--seeds", "1", "--out", TMP / "gen_out", "--dry-run")
        self.assertEqual([v.split()[0] for v in d["filled_in"]], ["bpm", "key"])
        code, d = run("gen", "--caption", "x", "--bpm", "120", "--key", "D major", "--seeds", "1", "--out", TMP / "gen_out", "--dry-run")
        self.assertNotIn("filled_in", d)
        code, d = run("gen", "--recipe", "minimax-music3", "--caption", "x", "--bpm", "100", "--seeds", "1",
                      "--out", TMP / "gen_out", "--dry-run")
        self.assertEqual(d["ignored"], ["bpm"])

    def test_naming_text2music_is_the_same_as_leaving_the_task_out(self):
        for name, r in mw.recipes().items():
            words = ("--lyrics", "[Verse] la") if r.get("graph") == "yue2" else ()
            plain, named = self.gen(name, *words), self.gen(name, *words, "--task", "text2music")
            self.assertEqual(named, plain, name)

    def test_yue2_cover_transcribes_the_melody(self):
        src = TMP / "yue_src.flac"
        src.write_bytes(b"x")
        code, d = self.gen("yue2-3b-int8", "--lyrics", "[Verse] la", "--task", "cover", "--src", src)
        g = d["jobs"][0]["graph"]
        self.assertEqual(self.node(g, "SheetSage2AudioToABC")["inputs"]["mode"], "melody")
        music = self.node(g, "YuE2GenerateMusic")["inputs"]
        self.assertEqual((music["abc"], music["mode"]), (["2", 0], "melody"))
        self.assertNotIn("YuE2GenerateABC", {n["class_type"] for n in g.values()})
        self.assertTrue([w for w in d["warnings"] if "SheetSage2" in w and "CC BY-NC" in w])
        code, d = self.gen("yue2-3b-int8", "--lyrics", "[Verse] la")  # no melody reader, so no such warning
        self.assertFalse([w for w in d.get("warnings", []) if "SheetSage2" in w])
        code, d = self.gen("yue2-3b-int8", "--lyrics", "[Verse] la", "--task", "cover", "--src", src, "--strength", "0.5")
        self.assertIn("do not apply", d["error"])
        code, d = self.gen("yue2-3b-int8", "--lyrics", "[Verse] la", "--task", "repaint", "--src", src)
        self.assertFalse(d["ok"])

    def test_stable_audio3_cover_starts_from_the_source(self):
        src = TMP / "sa3_loop.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=220:d=2.5", str(src)], check=True)
        code, d = self.gen("stable-audio3-medium", "--task", "cover", "--src", src)
        self.assertEqual(code, 0, d)
        g, other = d["jobs"][0]["graph"], d["jobs"][1]["graph"]
        self.check_links(g)
        kinds = {n["class_type"] for n in g.values()}
        self.assertFalse(kinds & {"KSampler", "EmptyLatentAudio"})  # KSampler's denoise is not a noise level
        sampler = self.node(g, "SamplerCustom")["inputs"]
        self.assertEqual(g[sampler["latent_image"][0]]["class_type"], "VAEEncodeAudio")
        self.assertEqual([sampler["noise_seed"], self.node(other, "SamplerCustom")["inputs"]["noise_seed"]], [11, 22])
        sig = [float(x) for x in self.node(g, "ManualSigmas")["inputs"]["sigmas"].split(",")]
        self.assertEqual((sig[0], sig[-1], len(sig)), (0.5, 0.0, d["params"]["steps"] + 1))
        self.assertEqual(sig, sorted(sig, reverse=True))
        last = g[self.node(g, "SaveAudio")["inputs"]["audio"][0]]
        self.assertEqual(last["class_type"], "TrimAudioDuration")
        self.assertAlmostEqual(last["inputs"]["duration"], 2.5, places=2)  # a loop keeps its length
        first = g[self.node(g, "VAEEncodeAudio")["inputs"]["audio"][0]]
        self.assertEqual(first["class_type"], "TrimAudioDuration")
        over = first["inputs"]["duration"] * 44100 % 4096  # not whole frames: the encoder cuts both ends and the take starts early
        self.assertTrue(4 < over < 16, over)
        self.assertGreater(first["inputs"]["duration"], 2.5)
        code, d = self.gen("stable-audio3-medium", "--task", "cover", "--src", src, "--strength", "0.3")
        self.assertTrue(self.node(d["jobs"][0]["graph"], "ManualSigmas")["inputs"]["sigmas"].startswith("0.70000,"))
        for extra, said in ((("--strength", "0"), "both ends"), (("--strength", "1"), "both ends"), (("--strength", "nan"), "both ends"),
                            (("--hints",), "ACE-Step")):
            code, d = self.gen("stable-audio3-medium", "--task", "cover", "--src", src, *extra)
            self.assertFalse(d["ok"])
            self.assertIn(said, d["error"])
        code, d = self.gen("stable-audio3-medium", "--task", "repaint", "--src", src)
        self.assertFalse(d["ok"])

    def sa3_cover(self, name, parts, rate=44100, *extra):
        """Dry-run a Stable Audio 3 cover of a mono WAV made of (samples, peak) square waves: (reply, its first graph)."""
        src = TMP / name
        with wave.open(str(src), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            for n, peak in parts:
                v = int(peak * 32767)
                w.writeframes(array("h", [v if i // 100 % 2 else -v for i in range(n)]).tobytes())
        code, d = run("gen", "--recipe", "stable-audio3-medium", "--caption", "soft bells", "--seeds", "1", "--out", TMP / "gen_out",
                      "--dry-run", "--task", "cover", "--src", src, *extra)
        return d, d["jobs"][0]["graph"] if d["ok"] else None

    def test_stable_audio3_cover_raises_a_quiet_source_and_lowers_the_take_again(self):
        d, g = self.sa3_cover("quiet.wav", [(44100, 0.005)])  # -46 dBFS: without the gain the takes stop following it
        self.check_links(g)
        up = g[g[self.node(g, "AudioConcat")["inputs"]["audio1"][0]]["inputs"]["audio"][0]]
        self.assertEqual((up["class_type"], up["inputs"]["volume"]), ("AudioAdjustVolume", 40))
        self.assertEqual(g[up["inputs"]["audio"][0]]["class_type"], "LoadAudio")
        down = g[g[self.node(g, "SaveAudio")["inputs"]["audio"][0]]["inputs"]["audio"][0]]
        self.assertEqual((down["class_type"], down["inputs"]["volume"]), ("AudioAdjustVolume", -40))
        self.assertEqual(g[down["inputs"]["audio"][0]]["class_type"], "VAEDecodeAudio")
        self.assertEqual(d["source_raised_db"], 40)
        self.assertIn("lowered", d["source_note"])
        d, g = self.sa3_cover("loud.wav", [(44100, 0.6)])
        self.assertNotIn("AudioAdjustVolume", {n["class_type"] for n in g.values()})
        self.assertNotIn("source_raised_db", d)

    def test_stable_audio3_cover_looks_at_the_part_it_sends(self):
        d, g = self.sa3_cover("late.wav", [(44100, 0.005), (44100, 0.6)], 44100, "--duration", "1")
        self.assertEqual(d["source_raised_db"], 40)
        d, g = self.sa3_cover("late.wav", [(44100, 0.005), (44100, 0.6)])
        self.assertNotIn("source_raised_db", d)
        for n, extra in ((44100, ("--duration", "1")), (88200, ())):  # what comes after the part is not sent, not even to fill a frame
            d, g = self.sa3_cover("late.wav", [(44100, 0.005), (44100, 0.6)], 44100, *extra)
            cut = g[self.node(g, "AudioConcat")["inputs"]["audio1"][0]]
            self.assertEqual(cut["class_type"], "TrimAudioDuration")
            self.assertEqual((cut["inputs"]["start_index"], round(cut["inputs"]["duration"] * 44100)), (0, n))
        for name, parts, extra in (("silent.wav", [(44100, 0)], ()), ("silent_start.wav", [(44100, 0), (44100, 0.6)], ("--duration", "1"))):
            d, g = self.sa3_cover(name, parts, 44100, *extra)
            self.assertFalse(d["ok"], name)
            self.assertIn("silent", d["error"])
        for parts in ([], [(1, 0.6)]):
            d, g = self.sa3_cover("short.wav", parts)
            self.assertFalse(d["ok"], parts)

    def test_stable_audio3_cover_keeps_every_sample_of_a_loop(self):
        for n, rate in ((100003, 44100), (44101, 44100), (120001, 48000), (4096 * 20, 44100)):  # none is a whole millisecond
            d, g = self.sa3_cover("exact.wav", [(n, 0.6)], rate)
            cut = g[self.node(g, "SaveAudio")["inputs"]["audio"][0]]["inputs"]["duration"]
            self.assertEqual(round(cut * rate), n)
            self.assertAlmostEqual(cut * rate, n, delta=0.05)

    def test_yue2_needs_lyrics_and_saves_its_score(self):
        code, d = run("gen", "--recipe", "yue2-3b-int8", "--caption", "x", "--out", TMP / "gen_err", "--dry-run")
        self.assertIn("lyrics", d["error"])
        code, d = self.gen("yue2-3b-int8", "--lyrics", "[Verse] la")
        g = d["jobs"][0]["graph"]
        self.assertEqual(self.node(g, "YuE2GenerateMusic")["inputs"]["abc"], ["2", 0])
        out = TMP / "yue_score"
        out.mkdir(exist_ok=True)
        entry = {"outputs": {"8": {"audio": [{"filename": "a.flac"}]}, "9": {"text": ["X:1"]}}, "status": {}}
        with mock.patch.object(mw.cq, "fetch", return_value=b"x"):
            takes = mw.fetch_comfy_takes("http://h", entry, out, "song", 5, "p")
        self.assertEqual(takes[0]["file"].with_suffix(".abc").read_text(encoding="utf-8"), "X:1")

    def test_comfy_cover_defaults_to_hints_and_strength_opts_out(self):
        for strength, hints in ((None, True), (0.5, False)):
            a = argparse.Namespace(task="cover", src=None, track=None, hints=False, strength=strength, duration=1.0)
            with self.assertRaises(mw.MwError):  # no --src: stops after the route is chosen
                mw.check_task(a, mw.recipes()["acestep-xl-sft"])
            self.assertEqual(a.hints, hints)

    def test_minimax_duration_pad_and_cap(self):
        code, d = self.gen("minimax-music3")
        te = self.node(d["jobs"][0]["graph"], "MiniMaxMusic3TextEncode")["inputs"]
        self.assertAlmostEqual(te["max_duration"], 72.0)
        self.assertEqual(te["lyrics"], "[instrumental]")
        code, d = run("gen", "--recipe", "minimax-music3", "--caption", "x", "--duration", "600", "--seeds", "1",
                      "--out", TMP / "gen_out", "--dry-run")
        self.assertEqual(self.node(d["jobs"][0]["graph"], "MiniMaxMusic3TextEncode")["inputs"]["max_duration"], 340.0)

    def test_rest_payload_options(self):
        code, d = self.gen("acestep-rest", "--bpm", "128", "--key", "A minor", "--lyrics", "[Chorus]\nhey")
        p = d["jobs"][0]["payload"]
        self.assertEqual((p["bpm"], p["key_scale"], p["lyrics"]), (128, "A minor", "[Chorus]\nhey"))

    def test_language_reaches_the_graph_and_the_payload(self):
        """--language sets ComfyUI's `language` and REST's `vocal_language`; lyrics in another script than the
        code sent, or with a per-line code (ACE-Step V1's romanised `[zh]` lines), draw a warning (harvest item
        comfyui-wiki-acestep, https://comfyui-wiki.com/en/tutorial/advanced/audio/ace-step/ace-step-v1)."""
        ru = "[Verse]\nутро над рекой"  # Cyrillic, made for this test
        lang = lambda d: [w for w in d.get("warnings", []) if "language" in w]
        code, d = self.gen("acestep-xl-sft", "--lyrics", ru, "--language", "ru")
        self.assertEqual(code, 0, d)
        self.assertEqual(self.node(d["jobs"][0]["graph"], "TextEncodeAceStepAudio1.5")["inputs"]["language"], "ru")
        self.assertEqual(lang(d), [])
        code, d = self.gen("acestep-xl-sft", "--lyrics", ru)
        self.assertEqual(self.node(d["jobs"][0]["graph"], "TextEncodeAceStepAudio1.5")["inputs"]["language"], "en")
        self.assertEqual(len(lang(d)), 1, d.get("warnings"))
        self.assertIn("Cyrillic", lang(d)[0])
        self.assertIn("--language ru", lang(d)[0])
        code, d = self.gen("acestep-xl-sft", "--lyrics", ru, "--set", '{"language": "uk"}')
        self.assertEqual(lang(d), [])
        code, d = self.gen("acestep-xl-sft", "--lyrics", "[Verse]\nwalking home beneath the city light")
        self.assertEqual(lang(d), [])
        code, d = self.gen("acestep-xl-sft")  # instrumental
        self.assertEqual(lang(d), [])
        code, d = self.gen("acestep-xl-sft", "--lyrics", "[verse]\n[es]camino a casa\n[es]bajo la luz")
        self.assertEqual(len(lang(d)), 1, d.get("warnings"))
        self.assertIn("V1 form", lang(d)[0])
        self.assertIn("rare in 1.5's own examples", lang(d)[0])
        self.assertIn("--language es", lang(d)[0])
        code, d = self.gen("acestep-xl-sft-pack", "--lyrics", ru, "--language", "ru")
        self.assertEqual(self.node(d["jobs"][0]["graph"], "AceStepSFTTextEncode")["inputs"]["language"], "ru")
        code, d = self.gen("acestep-rest", "--lyrics", ru, "--language", "ru")
        p = d["jobs"][0]["payload"]
        self.assertEqual((p["vocal_language"], p["use_cot_language"]), ("ru", False))
        self.assertEqual(lang(d), [])
        code, d = self.gen("acestep-rest", "--lyrics", ru)  # no code sent: the server's planner detects the language
        self.assertNotIn("vocal_language", d["jobs"][0]["payload"])
        self.assertEqual(lang(d), [])
        code, d = self.gen("acestep-rest", "--lyrics", ru, "--language", "ja")
        self.assertEqual(len(lang(d)), 1, d.get("warnings"))
        code, d = self.gen("minimax-music3", "--lyrics", ru, "--language", "ru")
        self.assertEqual(d["ignored"], ["language"])
        self.assertEqual(lang(d), [])
        code, d = self.gen("acestep-xl-sft", "--language", "xx")
        self.assertNotEqual(code, 0)
        self.assertIn("unknown --language", d["error"])

    def test_per_line_language_code_alone_on_a_line_and_plain_section_tags(self):
        """A language code alone on its own line, or before the text after a space, counts as a per-line code; a
        section tag never does. Lyrics made for this test, in the shape of 6 of the 200 prompts in ACE-Step 1.5's
        examples/text2music at ca1e85f."""
        lang = lambda d: [w for w in d.get("warnings", []) if "language" in w]
        code, d = self.gen("acestep-xl-sft", "--lyrics", "[Verse]\n[zh]\nwo3 zou3 zai4 he2 bian1\n[en]\nwalking by the river", "--language", "zh")
        self.assertEqual(code, 0, d)
        self.assertEqual(len(lang(d)), 2, d.get("warnings"))
        self.assertTrue(any("1 lyric line(s) from line 2 start with [zh]" in w for w in lang(d)), lang(d))
        self.assertTrue(any("1 lyric line(s) from line 4 start with [en]" in w for w in lang(d)), lang(d))
        self.assertFalse(any("1.5 takes" in w or "V1 syntax" in w for w in lang(d)), lang(d))
        code, d = self.gen("acestep-xl-sft", "--lyrics", "[Verse]\n[ko] gang-eul ttara geotneun bam\n[ko] byeol-i tteo-oreune", "--language", "ko")
        self.assertEqual(len(lang(d)), 1, d.get("warnings"))
        self.assertIn("2 lyric line(s) from line 2 start with [ko]", lang(d)[0])
        tags = "[Intro]\n[Verse]\nwalking home beneath the city light\n[Chorus]\nsing it out tonight\n[Bridge]\n[inst]\n[Outro]"
        code, d = self.gen("acestep-xl-sft", "--lyrics", tags)
        self.assertEqual(code, 0, d)
        self.assertEqual(lang(d), [])

    def test_rest_warns_on_dropped_timesteps_and_unseeded_planner(self):
        def warned(d, text):
            return any(text in w for w in d.get("warnings", []))
        code, d = self.gen("acestep-rest", "--set", '{"timesteps": "0.97,0.5,0"}')
        self.assertEqual(code, 0, d)
        self.assertTrue(warned(d, "drops `timesteps`"), d)
        self.assertTrue(warned(d, "will not re-render"), d)  # the recipe plans with thinking on
        self.assertEqual(sum("re-render" in w for w in d["warnings"]), 1)  # once per run, not per seed
        code, d = self.gen("acestep-rest", "--set", '{"thinking": false, "use_cot_caption": false}')
        self.assertFalse(warned(d, "re-render") or warned(d, "timesteps"), d)
        code, d = self.gen("acestep-rest", "--set", '{"thinking": false}')  # the caption rewrite still samples
        self.assertTrue(warned(d, "will not re-render"), d)
        code, d = self.gen("acestep-xl-sft")
        self.assertFalse(warned(d, "re-render"), d)  # ComfyUI seeds its planner
        if HAVE_FFMPEG:
            code, d = run("gen", "--recipe", "acestep-rest", "--task", "cover", "--src", FX["tone"], "--caption", "x",
                          "--seeds", "1", "--out", TMP / "gen_out", "--dry-run")
            self.assertFalse(warned(d, "re-render"), d)  # source tasks run with the planner off

    def test_rest_says_what_a_turbo_dit_does_with_steps_shift_and_cfg(self):
        """Turbo forces guidance to 1.0, is cut to 8 steps by the server and was given schedules for shift 1, 2 and 3 at 8 steps
        (harvest item acestep15-model-cards, https://huggingface.co/ACE-Music, upstream code at 2e59c9d)."""
        def turbo(*args):
            code, d = self.gen("acestep-rest", "--set", '{"thinking": false, "use_cot_caption": false}', *args)
            self.assertEqual(code, 0, d)
            return [w for w in d.get("warnings", []) if "turbo" in w or "DiT" in w]
        self.assertEqual(turbo(), [])
        self.assertEqual(turbo("--steps", "8", "--shift", "2"), [])
        w = turbo("--steps", "50")
        self.assertEqual(len(w), 1, w)  # what runs is the plain 8-step schedule
        self.assertIn("clamps inference_steps 50 to 8", w[0])
        w = turbo("--cfg", "5")
        self.assertEqual(len(w), 1, w)
        self.assertIn("cfg 5 does nothing", w[0])
        self.assertEqual(len(turbo("--shift", "4")), 1)
        self.assertEqual(turbo("--model", "acestep-v15-xl-sft", "--steps", "50", "--cfg", "7"), [])
        self.assertEqual(turbo("--model", "acestep-v15-turbo-continuous", "--shift", "4.5"), [])
        self.assertIn("acestep-v15-xl-turbo gets 6 steps at shift 2.5",
                      turbo("--model", "acestep-v15-xl-turbo", "--steps", "6", "--shift", "2.5")[0])
        self.assertIn("gets 8 steps at shift 2.5", turbo("--steps", "12", "--shift", "2.5")[1])
        self.assertEqual(mw.turbo_warnings({"inference_steps": 50}, "lego"), [])  # base-only tasks run a base DiT
        # --set may carry numbers as strings, as main accepted before these warnings
        self.assertIn("inference_steps 12 to 8", turbo("--set", '{"inference_steps": "12"}')[0])
        self.assertIn("cfg 4 does nothing", mw.turbo_warnings({"guidance_scale": "4"}, "text2music")[0])
        self.assertEqual(mw.turbo_warnings({"inference_steps": "many"}, "text2music"), [])
        self.assertIn("gets 1 step at shift", mw.turbo_warnings({"inference_steps": 1}, "text2music")[0])
        # turbo-continuous sets is_turbo as well, so the server caps its steps and cfg too; any shift from 1 to 5 is its own
        w = mw.turbo_warnings({"model": "acestep-v15-turbo-continuous", "inference_steps": 40,
                               "guidance_scale": 6, "shift": "5"}, "text2music")
        self.assertEqual(["cfg 6 does nothing" in w[0], "40 to 8" in w[1], len(w)], [True, True, 2], w)

    def test_rest_cover_plan_says_what_the_two_strengths_do(self):
        """Schedule arithmetic of ACE-Step 1.5 at 2e59c9d (harvest item gary4juce,
        https://github.com/betweentwomidnights/gary4juce)."""
        def plan(**kw):
            p, w = mw.cover_plan({"task_type": "cover", **kw})
            return (p["steps_run"], p["start_noise"], p["source_steps"]), w
        self.assertEqual(plan(), ((8, 1.0, 8), []))
        self.assertEqual(plan(cover_noise_strength=0.2, audio_cover_strength=0.3), ((5, 0.833, 1), []))
        self.assertEqual(plan(cover_noise_strength=0.2, audio_cover_strength=0.7), ((5, 0.833, 3), []))
        self.assertEqual(plan(cover_noise_strength=1), ((1, 0.3, 1), []))  # the closest start still holds 30 % noise
        got, w = plan(audio_cover_strength=0.1)
        self.assertEqual(got, (8, 1.0, 0))
        self.assertIn("the take ignores it; 0.13 gives one step", w[0])
        self.assertEqual(plan(audio_cover_strength=0.13), ((8, 1.0, 1), []))
        got, w = plan(cover_noise_strength=0.02)
        self.assertEqual(got, (8, 1.0, 8))
        self.assertIn("0.03 is the lowest that does", w[0])
        self.assertEqual(plan(cover_noise_strength=0.03), ((7, 0.955, 7), []))
        got, w = plan(cover_noise_strength=0.9, audio_cover_strength=0.5)
        self.assertEqual((got, len(w)), ((1, 0.3, 0), 1))
        self.assertNotIn("ignores it", w[0])  # it still starts from the source
        self.assertEqual(plan(inference_steps=20)[0][0], 8)
        self.assertEqual(plan(inference_steps=50, model="acestep-v15-xl-sft", audio_cover_strength=0.5)[0], (50, 1.0, 25))
        self.assertIn("no later start", plan(inference_steps=1, cover_noise_strength=0.4)[1][0])
        for bad in ({"inference_steps": 0}, {"inference_steps": -3}, {"shift": 0}, {"shift": -2}, {"task_type": "repaint"},
                    {"audio_cover_strength": float("nan")}, {"cover_noise_strength": float("inf")},
                    {"model": "no-such-model"}, {"model": "ACESTEP-V15-TURBO"}, {"model": 7}):
            self.assertEqual(mw.cover_plan({"task_type": "cover", **bad}), (None, []), bad)
        # what the server cannot parse, null and "" become its own defaults; it reads camelCase names too
        for steps in (20.5, "20.5", 50.0, 4.5, "many", "", None):
            self.assertEqual(plan(inference_steps=steps, model="acestep-v15-sft")[0], (8, 1.0, 8), steps)
        self.assertEqual(plan(inference_steps="50", model="acestep-v15-sft")[0], (50, 1.0, 50))
        self.assertEqual(plan(shift=None, cover_noise_strength=None, audio_cover_strength="0.5"), ((8, 1.0, 4), []))
        self.assertEqual(plan(audio_cover_strength=False), ((8, 1.0, 8), []))
        self.assertEqual(plan(coverNoiseStrength=0.2, cover_strength=0.5, inferenceSteps=6), plan(
            cover_noise_strength=0.2, audio_cover_strength=0.5, inference_steps=6))

    def test_rest_cover_hints_work_when_followed(self):
        """Each value a warning names must do what it says, ties included (steps 5 at shift 1 has one at 0.1)."""
        seen = 0
        for n in range(1, 9):
            for shift in (0.8, 1, 2, 3, 4, 5.5):
                base = {"task_type": "cover", "inference_steps": n, "shift": shift}
                for field in ("cover_noise_strength", "audio_cover_strength"):
                    for v in (0.001, 0.05, 0.1, 0.12):
                        for w in mw.cover_plan({**base, field: v})[1]:
                            m = re.search(r"; ([\d.]+) (is the lowest|gives one)", w)
                            if m:
                                seen += 1
                                self.assertEqual(mw.cover_plan({**base, field: float(m[1])})[1], [], (base, w))
        self.assertGreater(seen, 100)
        w = mw.cover_plan({"task_type": "cover", "inference_steps": 5, "shift": 1, "cover_noise_strength": 0.1})[1]
        self.assertIn("0.11 is the lowest", w[0])

    def test_rest_cover_plan_says_a_mac_ignores_the_noise_start(self):
        """Upstream's MLX path (service_generate_execute.py at 2e59c9d) is never given cover_noise_strength."""
        base = {"task_type": "cover", "audio_cover_strength": 0.5}
        self.assertIn("all 8 steps run from pure noise and 4 see", mw.cover_plan({**base, "cover_noise_strength": 0.2})[0]["note"])
        self.assertNotIn("note", mw.cover_plan(base)[0])

    @NEEDS_FFMPEG
    def test_rest_cover_noise_and_no_fsq(self):
        def cover(*args, recipe="acestep-rest", task=("--task", "cover", "--src", FX["tone"])):
            return run("gen", "--recipe", recipe, *task, "--caption", "x", "--seeds", "1", "--out", TMP / "gen_out", "--dry-run", *args)
        code, d = cover("--cover-noise", "0.2", "--strength", "0.5", "--no-fsq")
        self.assertEqual(code, 0, d)
        p = d["jobs"][0]["payload"]
        self.assertEqual((p["task_type"], p["cover_noise_strength"], p["audio_cover_strength"]), ("cover-nofsq", 0.2, 0.5))
        self.assertEqual((d["cover_plan"]["steps_run"], d["cover_plan"]["source_steps"]), (5, 2))
        self.assertNotIn("warnings", d)
        code, d = cover()
        self.assertNotIn("cover_noise_strength", d["jobs"][0]["payload"])
        self.assertEqual(d["jobs"][0]["payload"]["task_type"], "cover")
        self.assertIn("does nothing", cover("--cover-noise", "0.01")[1]["warnings"][0])
        self.assertIn("--strength takes 0 to 1", cover("--strength", "nan")[1]["error"])
        for bad in ("nan", "-0.1", "1.5"):
            self.assertIn("takes 0 to 1", cover("--cover-noise=" + bad)[1]["error"])
        for kw in ({"recipe": "acestep-xl-sft"}, {"task": ()}, {"task": ("--task", "repaint", "--src", FX["tone"])}):
            for opt in (("--cover-noise", "0.2"), ("--no-fsq",)):
                self.assertIn("REST route", cover(*opt, **kw)[1]["error"])

    def test_rest_sends_cfg_steps_and_set_and_names_ignored_options(self):
        code, d = self.gen("acestep-rest", "--cfg", "5", "--steps", "32", "--shift", "2", "--set", '{"use_adg": true}', "--sampler", "euler")
        p = d["jobs"][0]["payload"]
        self.assertEqual((p["guidance_scale"], p["inference_steps"], p["shift"], p["use_adg"]), (5.0, 32, 2.0, True))
        self.assertEqual(d["ignored"], ["sampler"])
        self.assertNotIn("task_type", p)

    def test_source_tasks_dry_run(self):
        src = FX.get("tone220") or __file__  # existence is all the dry run checks without ffmpeg
        if not HAVE_FFMPEG:
            self.skipTest("the source length comes from ffprobe")
        code, d = run("gen", "--recipe", "acestep-rest", "--task", "lego", "--src", src, "--track", "percussion",
                      "--caption", "light tambourine", "--start", "2", "--end", "8", "--seeds", "1", "--out", TMP / "gen_out", "--dry-run")
        self.assertEqual(code, 0, d)
        p = d["jobs"][0]["payload"]
        self.assertEqual((p["task_type"], p["track_name"], p["repainting_start"], p["repainting_end"]), ("lego", "percussion", 2.0, 8.0))
        self.assertEqual((p["thinking"], p["use_cot_caption"], p["inference_steps"], p["audio_duration"]), (False, False, 50, 12.0))
        self.assertIs(p["dcw_enabled"], False)
        self.assertEqual(d["jobs"][0]["upload"]["src_audio"], str(Path(src)))
        code, d = run("gen", "--recipe", "acestep-rest", "--task", "complete", "--src", src, "--track", "drums, bass",
                      "--caption", "x", "--duration", "20", "--seeds", "1", "--out", TMP / "gen_out", "--dry-run")
        p = d["jobs"][0]["payload"]
        self.assertEqual((p["track_classes"], p["audio_duration"]), (["drums", "bass"], 20.0))
        code, d = run("gen", "--recipe", "acestep-rest", "--task", "cover", "--src", src, "--strength", "0.4",
                      "--caption", "x", "--seeds", "1", "--out", TMP / "gen_out", "--dry-run")
        p = d["jobs"][0]["payload"]
        self.assertEqual((p["task_type"], p["audio_cover_strength"], p["inference_steps"] if "inference_steps" in p else None), ("cover", 0.4, None))
        code, d = run("gen", "--recipe", "acestep-rest", "--task", "extract", "--src", src, "--track", "vocals",
                      "--seeds", "1", "--out", TMP / "gen_out", "--dry-run")
        self.assertEqual(code, 0, d)  # extract needs no caption

    def test_source_task_errors(self):
        src = __file__
        cases = [
            (("--task", "lego", "--track", "woodwinds"), "needs --src"),
            (("--task", "lego", "--src", src), "needs --track"),
            (("--task", "lego", "--src", src, "--track", "flute"), "a flute is woodwinds"),
            (("--task", "complete", "--src", src, "--track", "drums,kazoo"), "unknown track kazoo"),
            (("--task", "cover", "--src", src, "--track", "drums"), "--track is for"),
            (("--src", src), "need --task"),
            (("--task", "lego", "--src", TMP / "missing.wav", "--track", "drums"), "missing.wav"),
        ]
        for extra, msg in cases:
            with self.subTest(extra=extra):
                code, d = run("gen", "--recipe", "acestep-rest", "--caption", "x", "--seeds", "1", "--out", TMP / "gen_err", "--dry-run", *extra)
                self.assertEqual(code, 1, d)
                self.assertIn(msg, d["error"])
        code, d = run("gen", "--task", "lego", "--src", src, "--track", "drums", "--caption", "x", "--out", TMP / "gen_err", "--dry-run")
        self.assertIn("REST server", d["error"])  # the default comfy recipe does cover and repaint only
        code, d = run("gen", "--recipe", "minimax-music3", "--task", "cover", "--src", src, "--caption", "x", "--out", TMP / "gen_err", "--dry-run")
        self.assertIn("the ACE-Step recipes do cover", d["error"])
        code, d = run("gen", "--task", "extract", "--src", src, "--track", "drums", "--out", TMP / "gen_err", "--dry-run")
        self.assertIn("acestep-xl-base", d["error"])  # sft cannot extract
        self.assertFalse((TMP / "gen_err").exists())

    def test_comfy_source_tasks_dry_run(self):
        if not HAVE_FFMPEG:
            self.skipTest("the source length comes from ffprobe")
        src = FX["tone"]
        code, d = run("gen", "--task", "cover", "--src", src, "--strength", "0.3", "--caption", "x", "--seeds", "1",
                      "--out", TMP / "gen_out", "--dry-run")
        self.assertEqual(code, 0, d)
        g = d["jobs"][0]["graph"]
        self.assertEqual((g["7"]["class_type"], g["7"]["inputs"]["audio"], g["11"]["inputs"]["audio"]),
                         ("VAEEncodeAudio", ["11", 0], "musicwright/" + Path(src).name))
        self.assertEqual((g["8"]["inputs"]["denoise"], g["5"]["inputs"]["generate_audio_codes"]), (0.7, False))
        code, d = run("gen", "--task", "repaint", "--src", src, "--start", "2", "--caption", "x", "--seeds", "1",
                      "--out", TMP / "gen_out", "--dry-run")
        g = d["jobs"][0]["graph"]
        m = g["7"]["inputs"]
        self.assertEqual((g["7"]["class_type"], m["samples"], m["start_s"], m["end_s"], g["8"]["inputs"]["denoise"]),
                         ("AudioLatentRepaintMask", ["12", 0], 2.0, 10.0, 1.0))  # no --end: to the end of the source
        code, d = run("gen", "--recipe", "acestep-xl-base", "--task", "extract", "--src", src, "--track", "drums",
                      "--seeds", "1", "--out", TMP / "gen_out", "--dry-run")
        self.assertEqual(code, 0, d)
        g = d["jobs"][0]["graph"]
        self.assertNotIn("7", g)
        self.assertEqual((g["5"]["class_type"], g["5"]["inputs"]["task_type"], g["5"]["inputs"]["track_name"]),
                         ("MWAceStep15TaskTextEncode", "extract", "drums"))
        self.assertEqual(g["5"]["inputs"]["text"], "")  # None would reach the model as the word "None"
        self.assertEqual((g["13"]["inputs"]["source_latents"], g["8"]["inputs"]["guider"], g["8"]["inputs"]["latent_image"]),
                         (["12", 0], ["13", 0], ["12", 0]))
        self.assertEqual((g["1"]["inputs"]["unet_name"], g["13"]["inputs"]["cfg"]), ("acestep_v1.5_xl_base_bf16.safetensors", 7.0))
        refs = [v for n in g.values() for v in n["inputs"].values() if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str)]
        self.assertTrue(all(r[0] in g for r in refs), refs)  # every link points at a node in the graph
        code, d = run("gen", "--task", "cover", "--hints", "--src", src, "--caption", "x", "--seeds", "1",
                      "--out", TMP / "gen_out", "--dry-run")
        self.assertEqual(code, 0, d)
        g = d["jobs"][0]["graph"]
        self.assertEqual((g["13"]["class_type"], g["5"]["inputs"]["task_type"], g["5"]["inputs"]["track_name"], g["15"]["inputs"]["denoise"]),
                         ("MWAceStep15CoverGuider", "cover", "None", 1.0))
        refs = [v for n in g.values() for v in n["inputs"].values() if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str)]
        self.assertTrue(all(r[0] in g for r in refs), refs)
        for extra, msg in ((("--strength", "0.5"), "does not apply"), (("--recipe", "acestep-rest"), "--hints is for")):
            code, d = run("gen", "--task", "cover", "--hints", "--src", src, "--caption", "x", "--out", TMP / "gen_err", "--dry-run", *extra)
            self.assertIn(msg, d["error"])

    def test_dry_run_creates_no_folder(self):
        code, d = run("gen", "--caption", "x", "--seeds", "1", "--out", TMP / "gen_dry_only", "--dry-run")
        self.assertEqual(code, 0, d)
        self.assertFalse((TMP / "gen_dry_only").exists())

    def test_takes_count_without_seeds(self):
        code, d = run("gen", "--caption", "x", "--takes", "4", "--out", TMP / "gen_out", "--dry-run")
        seeds = [j["seed"] for j in d["jobs"]]
        self.assertEqual(len(set(seeds)), 4)

    def test_errors_fail_soft(self):
        code, d = run("gen", "--recipe", "nope", "--caption", "x", "--out", TMP / "gen_out", "--dry-run")
        self.assertEqual(code, 1)
        self.assertIn("unknown recipe", d["error"])
        code, d = run("gen", "--out", TMP / "gen_out", "--dry-run")
        self.assertIn("--caption", d["error"])

    def test_real_gen_with_no_host_fails_soft(self):
        code, d = run("gen", "--caption", "x", "--seeds", "1", "--out", TMP / "gen_out", "--timeout", "5")
        self.assertEqual(code, 1)
        self.assertIn("no ComfyUI host", d["error"])
        code, d = run("gen", "--recipe", "acestep-rest", "--caption", "x", "--seeds", "1", "--out", TMP / "gen_out")
        self.assertEqual(code, 1)
        self.assertIn("no ACE-Step REST server", d["error"])


class Studio(unittest.TestCase):
    def setUp(self):
        self.home = TMP / ("studio_" + self._testMethodName)
        self.old = os.environ["MUSICWRIGHT_HOME"]
        os.environ["MUSICWRIGHT_HOME"] = str(self.home)

    def tearDown(self):
        os.environ["MUSICWRIGHT_HOME"] = self.old

    def test_verdict_ledger_and_studio(self):
        d = TMP / "proj_ledger"
        run("new", d, "--name", "Boss", "--use", "game-cue")
        takes = d / "takes"
        a, b = takes / "boss_s11.wav", takes / "boss_s22.wav"
        for f in (a, b):
            f.write_bytes(b"RIFF")
        for f, seed in ((a, 11), (b, 22)):
            mw.append_jsonl(d / "ledger.jsonl", {"type": "take", "date": mw.now(), "take": f.stem, "file": str(f.resolve()),
                                                 "route": "comfy", "recipe": "acestep-xl-sft", "model": "m", "seed": seed,
                                                 "caption": "dark brass", "lyrics": None, "duration_s": 60, "params": {"cfg": 4.5}})
        code, v = run("verdict", a, "keep", "--note", "the horn line works", "--by", "tester")
        self.assertEqual(code, 0)
        self.assertTrue(v["matched_take"])
        self.assertEqual(Path(v["ledger"]).resolve(), (d / "ledger.jsonl").resolve())
        self.assertEqual(v["recorded"]["take"], "boss_s11")
        self.assertEqual(v["recorded"]["by"], "tester")
        st = mw.read_jsonl(self.home / "verdicts.jsonl")
        self.assertEqual(len(st), 1)
        self.assertEqual(st[0]["recipe"]["seed"], 11)
        self.assertEqual(st[0]["recipe"]["caption"], "dark brass")
        code, led = run("ledger", d)
        self.assertEqual(code, 0)
        self.assertEqual([t["take"] for t in led["takes"]], ["boss_s11", "boss_s22"])
        self.assertEqual(led["takes"][0]["verdicts"][0]["verdict"], "keep")
        self.assertEqual(led["unjudged"], ["boss_s22"])
        code, led = run("ledger", takes)  # found from a subfolder
        self.assertEqual(code, 0)
        self.assertEqual(led["unjudged"], ["boss_s22"])

    def test_slots_ship_only_a_person_s_pick(self):
        d = TMP / "proj_slots"
        run("new", d, "--name", "Sfx", "--use", "game-cue")
        names = ["step_a", "step_b", "door_a", "door_b", "bell_a", "bell_b"]
        for n in names:
            f = d / "takes" / f"{n}.wav"
            f.write_bytes(b"RIFF" + n.encode())
            mw.append_jsonl(d / "ledger.jsonl", {"type": "take", "date": mw.now(), "take": n, "file": str(f.resolve())})
        (d / "slots.json").write_text(json.dumps({"slots": {
            "step": {"candidates": ["step_a", "step_b"], "default": "step_a"},
            "door": {"candidates": ["door_a", "door_b"], "default": "door_b"},
            "bell": {"candidates": ["bell_a", "bell_b"]}, "horn": {"candidates": []}}}), encoding="utf-8")
        run("verdict", d / "takes" / "step_a.wav", "reject", "--by", "tester")
        run("verdict", d / "takes" / "step_b.wav", "keep", "--by", "tester")
        run("verdict", d / "takes" / "door_b.wav", "keep", "--by", "agent")
        run("verdict", d / "takes" / "bell_a.wav", "keep")
        run("verdict", d / "takes" / "bell_b.wav", "keep")
        code, r = run("slots", d)
        self.assertEqual(code, 0)
        st = {s["slot"]: s["status"] for s in r["slots"]}
        self.assertEqual(st, {"step": "picked", "door": "waiting for ears", "bell": "several keeps", "horn": "no candidates"})
        self.assertEqual(r["slots"][0]["pick"], "step_b")
        code, r = run("slots", d, "--ship")
        self.assertEqual(code, 1)
        self.assertEqual(r["waiting"], ["door", "bell", "horn"])
        self.assertEqual([s["slot"] for s in r["shipped"]], ["step"])
        self.assertEqual((d / "out" / "step.wav").read_bytes(), b"RIFFstep_b")
        self.assertFalse((d / "out" / "door.wav").exists())

    def test_verdict_on_unknown_take_still_records(self):
        d = TMP / "proj_unknown"
        run("new", d, "--name", "x", "--use", "song")
        code, v = run("verdict", d / "takes" / "missing.wav", "reject")
        self.assertEqual(code, 1)
        self.assertIn("no such file", v["error"])
        loose = d / "takes" / "loose.wav"
        loose.write_bytes(b"RIFF")
        code, v = run("verdict", loose, "reject")
        self.assertEqual(code, 0)
        self.assertFalse(v["matched_take"])
        self.assertEqual(v["recorded"]["take"], "loose")
        self.assertEqual(len(mw.read_jsonl(d / "ledger.jsonl")), 1)

    def test_ledger_missing(self):
        empty = TMP / "no_ledger_here"
        empty.mkdir(exist_ok=True)
        code, d = run("ledger", empty)
        if code == 1:  # a ledger above the temp folder would be found instead; only check the soft failure shape
            self.assertIn("no ledger.jsonl", d["error"])

    def test_note_appends(self):
        code, n = run("note", "taste", "likes bright flute leads", "--source", "verdict 2026-10-17")
        self.assertEqual(code, 0)
        run("note", "taste", "rejects drones")
        text = (self.home / "taste.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Taste notes"))
        self.assertIn("likes bright flute leads (source: verdict 2026-10-17)", text)
        self.assertIn("rejects drones", text)
        self.assertEqual(text.count("\n- "), 2)
        for kind, fname in mw.NOTE_FILES.items():
            run("note", kind, "x")
            self.assertTrue((self.home / fname).is_file())


@NEEDS_FFMPEG
class Measure(unittest.TestCase):
    def test_tone_levels(self):
        code, d = run("measure", FX["tone"])
        self.assertEqual(code, 0)
        m = d["files"][0]
        self.assertAlmostEqual(m["duration_s"], 10.0, delta=0.01)
        self.assertEqual((m["sample_rate"], m["channels"]), (RATE, 2))
        self.assertTrue(-30 < m["lufs_i"] < -15, m["lufs_i"])
        self.assertAlmostEqual(m["sample_peak_db"], -21.07, delta=0.3)
        self.assertAlmostEqual(m["true_peak_dbtp"], m["sample_peak_db"], delta=0.3)
        self.assertEqual((m["head_silence_s"], m["tail_silence_s"]), (0.0, 0.0))
        self.assertEqual(m["warnings"], [])

    def test_tail_silence_warns(self):
        m = run("measure", FX["tail"])[1]["files"][0]
        self.assertAlmostEqual(m["tail_silence_s"], 5.0, delta=0.1)
        self.assertTrue(any("silence at the end" in w for w in m["warnings"]), m["warnings"])

    def test_clipping_warns(self):
        m = run("measure", FX["clipped"])[1]["files"][0]
        self.assertGreater(m["sample_peak_db"], -0.1)
        self.assertTrue(any("clipping likely" in w for w in m["warnings"]), m["warnings"])
        self.assertTrue(any("true peak" in w for w in m["warnings"]), m["warnings"])

    def test_several_files_and_missing_file(self):
        code, d = run("measure", FX["tone"], FX["clicks"])
        self.assertEqual(len(d["files"]), 2)
        code, d = run("measure", TMP / "nope.wav")
        self.assertEqual(code, 1)
        self.assertIn("no such file", d["error"])

    def test_silence_and_a_blip_have_no_loudness(self):
        # ebur128 prints -70.0 LUFS for both; that is its floor, not a loudness
        silent = lavfi(f"anullsrc=r={RATE}:cl=stereo", TMP / "audio" / "silent.wav", af="atrim=end=5")
        blip = lavfi(f"sine=frequency=440:sample_rate={RATE}:duration=0.2", TMP / "audio" / "blip.wav")
        for m in run("measure", silent, blip)[1]["files"]:
            self.assertIsNone(m["lufs_i"], m)
            self.assertTrue(any("no measurable loudness" in w for w in m["warnings"]), m)
            code, d = run("master", m["file"], "--out", TMP / "never.wav")
            self.assertEqual(code, 1)
            self.assertIn("nothing to master", d["error"])
        self.assertFalse((TMP / "never.wav").exists())

    def test_ffmpeg_env_override_finds_ffprobe_beside_it(self):
        os.environ["MUSICWRIGHT_FFMPEG"] = shutil.which("ffmpeg")
        try:
            probe = Path(mw.ffmpeg_bin("ffprobe"))
            self.assertTrue(probe.name.lower().startswith("ffprobe"))
            self.assertEqual(run("measure", FX["tone"])[0], 0)
        finally:
            os.environ.pop("MUSICWRIGHT_FFMPEG", None)


@NEEDS_FFMPEG
class Sheet(unittest.TestCase):
    def test_sheet_png(self):
        dst = TMP / "sheets" / "two.png"
        code, d = run("sheet", FX["tone"], FX["clicks"], "--out", dst, "--width", "400", "--measure")
        self.assertEqual(code, 0, d)
        self.assertTrue(dst.is_file())
        data = dst.read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertGreater(len(data), 1000)
        w, h = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        self.assertEqual((w, h), (400, 2 * (240 + 70)))
        self.assertEqual(d["rows"], ["tone.wav", "clicks.wav"])
        self.assertEqual(len(d["measure"]), 2)


@NEEDS_FFMPEG
class Master(unittest.TestCase):
    def test_master_to_presets(self):
        for preset in ("game-music", "streaming"):
            with self.subTest(preset=preset):
                dst = TMP / f"master_{preset}.wav"
                code, d = run("master", FX["tone"], "--preset", preset, "--out", dst)
                self.assertEqual(code, 0, d)
                target = mw.presets()[preset]["lufs"]
                self.assertEqual(d["target"]["lufs"], target)
                self.assertLessEqual(abs(d["after"]["lufs_i"] - target), 1.0, d["after"])
                self.assertLessEqual(abs(run("measure", dst)[1]["files"][0]["lufs_i"] - target), 1.0)
                self.assertEqual(d["after"]["sample_rate"], 48000)

    def test_master_shared_gain_keeps_differences(self):
        quiet = stereo("0.05*sin(2*PI*440*t)", "0.05*sin(2*PI*440*t)", "sg_quiet.wav")
        loud = stereo("0.3*sin(2*PI*440*t)", "0.3*sin(2*PI*440*t)", "sg_loud.wav")
        src = [mw.measure_file(p)["lufs_i"] for p in (quiet, loud)]
        code, d = run("master", quiet, loud, "--shared-gain", "--lufs", "-24", "--tp", "-1", "--out", TMP / "shared")
        self.assertEqual(code, 0, d)
        self.assertEqual(d["mode"], "shared-gain")
        got = [f["after"]["lufs_i"] for f in d["files"]]
        self.assertAlmostEqual(got[1], -24, delta=0.3)  # the loudest lands on the target
        self.assertAlmostEqual(got[1] - got[0], src[1] - src[0], delta=0.2)  # the difference survives
        self.assertEqual(d["warnings"], [])
        code, d = run("master", quiet, loud, "--shared-gain", "--lufs", "-6", "--tp", "-6", "--out", TMP / "shared2")
        self.assertEqual(code, 0, d)  # a peak ceiling holds the gain down, with no limiter
        self.assertLessEqual(d["files"][1]["after"]["true_peak_dbtp"], -5.8)
        self.assertIn("under the target", d["warnings"][0])

    def test_gen_sft_pack_refuses_source_tasks(self):
        code, d = run("gen", "--recipe", "acestep-xl-sft-pack", "--task", "cover", "--src", FX["tone"], "--caption", "x", "--dry-run")
        self.assertEqual(code, 1)
        self.assertIn("text to music only", d["error"])

    def test_master_shared_gain_refusals(self):
        for args, text in ((["master", FX["tone"], FX["bed"]], "--shared-gain"),
                           (["master", FX["tone"], "--shared-gain"], "two or more"),
                           (["master", FX["tone"], FX["bed"], "--shared-gain", "--peak", "-6"], "--peak")):
            code, d = run(*args)
            self.assertFalse(d["ok"], args)
            self.assertIn(text, d["error"])

    def test_master_overrides_and_default_name(self):
        code, d = run("master", FX["tone220"], "--preset", "web-video", "--lufs", "-20", "--tp", "-2", "--rate", "44100")
        self.assertEqual(code, 0, d)
        self.assertTrue(d["out"].endswith("tone220_web-video.wav"))
        self.assertLessEqual(abs(d["after"]["lufs_i"] + 20), 1.0)
        self.assertEqual(d["after"]["sample_rate"], 44100)
        os.remove(d["out"])

    def test_master_custom_target_is_named_custom(self):
        code, d = run("master", FX["tone220"], "--lufs", "-20")
        self.assertEqual(code, 0, d)
        self.assertEqual(d["preset"], "custom")
        self.assertTrue(d["out"].endswith("tone220_custom.wav"))
        self.assertIsNone(d["preset_note"])
        os.remove(d["out"])

    def test_dynamic_mode_on_a_steady_tone_does_not_blame_peaks(self):
        dst = TMP / "master_steady.wav"
        code, d = run("master", FX["tone"], "--preset", "streaming", "--out", dst)
        self.assertEqual(code, 0, d)
        self.assertLess(d["before"]["lra"], 1)
        for w in d["warnings"]:
            self.assertNotIn("peaks allow", w)

    def steps(self, name, hits=0.0):
        """Four 6 s steps, each 8 dB louder: a loudness range far over 11 LU, as a film cue that builds has. Hits: a 5 ms peak on each."""
        return lavfi(f"aevalsrc='0.012*pow(10,floor(t/6)*8/20)*sin(2*PI*440*t)+{hits}*lt(mod(t,6),0.005)*sin(2*PI*1000*t)':s={RATE}:d=24",
                     TMP / "audio" / name, extra=("-ac", "2"))

    def test_a_wide_source_gets_one_gain_and_keeps_its_steps(self):
        src = self.steps("wide.wav")
        dst = TMP / "wide_master.wav"
        code, d = run("master", src, "--preset", "broadcast", "--out", dst)
        self.assertEqual(code, 0, d)
        self.assertGreater(d["before"]["lra"], 15)  # over the 11 LU loudnorm squeezed every source to
        self.assertEqual((d["normalization"], d["warnings"]), ("linear", []))
        self.assertAlmostEqual(d["after"]["lufs_i"], -23, delta=0.2)
        for k in range(4):  # every step moved by the reported gain
            t = 6 * k + 2
            self.assertAlmostEqual(mean_volume(dst, t, t + 3) - mean_volume(src, t, t + 3), d["gain_db"], delta=0.15)

    def test_dynamic_mode_names_its_cause(self):
        src = self.steps("wide_hits.wav", 0.8)
        code, d = run("master", src, "--preset", "streaming", "--out", TMP / "hot_master.wav")
        self.assertEqual((code, d["normalization"], d["gain_db"]), (0, "dynamic", None), d)
        self.assertRegex(d["warnings"][0], r"the target needs \+\d+\.\d dB and the peaks allow \+\d+\.\d")
        code, d = run("master", src, "--preset", "broadcast", "--lra", "8", "--out", TMP / "squeezed.wav")
        self.assertEqual((code, d["normalization"]), (0, "dynamic"), d)
        self.assertIn("--lra 8", d["warnings"][0])
        self.assertLess(d["after"]["lra"], d["before"]["lra"] - 3)  # asked for, and done

    def test_shared_gain_keeps_files_of_one_name_apart(self):
        a = lavfi(f"sine=frequency=440:sample_rate={RATE}:duration=3", self.sub("one") / "cue.wav")
        b = lavfi(f"sine=frequency=880:sample_rate={RATE}:duration=3", self.sub("two") / "cue.wav", af="volume=-6dB")
        code, d = run("master", a, b, "--shared-gain", "--lufs", "-24", "--out", TMP / "same_names")
        self.assertEqual(code, 0, d)
        self.assertEqual([Path(f["out"]).name for f in d["files"]], ["cue_shared.wav", "cue_shared_2.wav"])
        self.assertAlmostEqual(d["files"][0]["after"]["lufs_i"] - d["files"][1]["after"]["lufs_i"], 6, delta=1)
        code, d = run("preview", a, b, "--out", TMP / "same_previews")
        self.assertEqual([Path(p["preview"]).name for p in d["previews"]], ["cue_normal.wav", "cue_normal_2.wav"])
        self.assertEqual([p["file"] for p in d["previews"]], [a, b])
        code, d = run("master", a, b, "--shared-gain", "--out", TMP / "folder.wav")
        self.assertIn("--out is a folder", d["error"])

    def sub(self, name):
        p = TMP / "names" / name
        p.mkdir(parents=True, exist_ok=True)
        return p

    def test_unknown_preset(self):
        code, d = run("master", FX["tone"], "--preset", "loud")
        self.assertEqual(code, 1)
        self.assertIn("unknown preset", d["error"])


@NEEDS_FFMPEG
class Edit(unittest.TestCase):
    def test_trim_fade_and_formats(self):
        for ext, codec in ((".wav", "pcm_s24le"), (".flac", "flac"), (".ogg", "vorbis"), (".mp3", "mp3")):
            with self.subTest(ext=ext):
                dst = TMP / f"edit{ext}"
                code, d = run("edit", FX["tone"], "--out", dst, "--start", "1", "--end", "4", "--fade-in", "0.5", "--fade-out", "1")
                self.assertEqual(code, 0, d)
                self.assertEqual(d["length_s"], 3.0)
                self.assertEqual(d["codec"], codec)
                self.assertAlmostEqual(d["duration_s"], 3.0, delta=0.06)

    def test_fades_are_applied(self):
        dst = TMP / "edit_fade.wav"
        run("edit", FX["tone"], "--out", dst, "--fade-in", "2", "--fade-out", "2")
        self.assertLess(mean_volume(dst, 0, 0.3), mean_volume(dst, 4, 6) - 10)
        self.assertLess(mean_volume(dst, 9.7, 10), mean_volume(dst, 4, 6) - 10)

    def test_an_end_past_the_file_still_fades(self):
        # the fade was timed from --end, so it never came and length_s was wrong
        dst = TMP / "edit_past.wav"
        code, d = run("edit", FX["tone"], "--out", dst, "--end", "12", "--fade-out", "2")
        self.assertEqual((code, d["length_s"]), (0, 10.0), d)
        self.assertIn("ends at 10 s", d["warnings"][0])
        self.assertLess(mean_volume(dst, 9.9, 10), mean_volume(dst, 4, 6) - 15)
        code, d = run("edit", FX["tone"], "--out", dst, "--start", "7", "--fade-out", "5")  # longer than the 3 s left
        self.assertIn("--fade-out 5", d["warnings"][0])
        self.assertLess(mean_volume(dst, 2.9, 3), mean_volume(dst, 0, 0.3) - 15)
        code, d = run("edit", FX["tone"], "--out", dst, "--start", "11")
        self.assertIn("past the end of the file", d["error"])

    def test_converting_a_loop_keeps_every_sample(self):
        # 8 bars at 90 bpm are 21.3333 s; the duration rounded to 1 ms used to cost 16 samples
        loop = lavfi(f"sine=frequency=300:sample_rate={RATE}:duration=22", TMP / "audio" / "bars90.wav", af="atrim=end_sample=1024000")
        for ext in (".flac", ".ogg"):
            code, d = run("edit", loop, "--out", TMP / f"bars90{ext}")
            self.assertEqual((code, frames_of(TMP / f"bars90{ext}")), (0, 1024000), d)

    def test_rate_and_bad_range(self):
        dst = TMP / "edit_rate.wav"
        code, d = run("edit", FX["tone"], "--out", dst, "--rate", "22050")
        self.assertEqual(d["sample_rate"], 22050)
        code, d = run("edit", FX["tone"], "--out", dst, "--start", "5", "--end", "2")
        self.assertEqual(code, 1)
        self.assertIn("end must be after start", d["error"])

    def test_a_picture_in_the_source_stays_out_of_an_ogg_and_an_m4a(self):
        # ffmpeg added a film, or a cover picture, as a Theora or H.264 stream, or stopped at the cover
        cover = TMP / "audio" / "cover.flac"
        ff("-i", FX["tone"], "-f", "lavfi", "-i", "color=red:size=64x64:rate=1:duration=1", "-map", "0:a", "-map", "1:v",
           "-c:a", "flac", "-c:v", "png", "-disposition:v:0", "attached_pic", cover)
        for cmd, src in (("edit", cover), ("edit", FX["video"]), ("master", cover)):
            for ext in ("ogg", "m4a"):
                dst = TMP / f"sound_of_{Path(src).stem}_{cmd}.{ext}"
                code, d = run(cmd, src, "--out", dst)
                self.assertEqual((code, d.get("error")), (0, None), dst.name)
                kinds = mw.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(dst)]).stdout.split()
                self.assertEqual(kinds, ["audio"], dst.name)
        film = run("measure", FX["video"])[1]["files"][0]
        self.assertEqual((film["sample_rate"], film["channels"], film["codec"]), (RATE, 1, "aac"))  # it gave the picture's: 0, 0 and mpeg4


@NEEDS_FFMPEG
class Join(unittest.TestCase):
    def test_join_with_lengths(self):
        # each part keeps length + xfade (the last only its length); each crossfade overlaps xfade,
        # so the cue lasts sum(lengths) and crossfade i starts at the sum of the first i lengths
        dst = TMP / "join_lengths.wav"
        code, d = run("join", FX["tone330"], FX["tone550"], FX["tone660"], "--out", dst, "--xfade", "1", "--lengths", "3,2.5,2")
        self.assertEqual(code, 0, d)
        self.assertAlmostEqual(d["duration_s"], 7.5, delta=0.01)
        self.assertEqual(d["crossfade_centres_s"], [3.0, 5.5])
        self.assertEqual((d["crossfade_starts_s"], d["warnings"]), ([3.0, 5.5], []))
        # they are where each crossfade starts: at 3.1 s the next part is still far down, half-way through both are level
        bp = "bandpass=f=550:width_type=q:w=8,bandpass=f=550:width_type=q:w=8"
        full = mean_volume(dst, 4.2, 5.2, bp)
        self.assertLess(mean_volume(dst, 3.02, 3.12, bp), full - 12)
        self.assertAlmostEqual(mean_volume(dst, 3.45, 3.55, bp), full - 3, delta=1)

    def test_a_part_too_short_for_its_slot_is_refused(self):
        # it moved every later hit forward and still reported the planned times
        code, d = run("join", FX["tone330"], FX["tone550"], "--out", TMP / "j_short.wav", "--lengths", "5.5,3", "--xfade", "1")
        self.assertEqual(code, 1, d)
        self.assertIn("tone330.wav lasts 6 s but needs 6.5", d["error"])
        self.assertFalse((TMP / "j_short.wav").exists())
        code, d = run("join", FX["tone330"], FX["tone550"], "--out", TMP / "j_last.wav", "--lengths", "4,8", "--xfade", "1")
        self.assertEqual(code, 0, d)  # a short last part moves no hit: the cue only ends early, and says so
        self.assertIn("ends 2.00 s early", d["warnings"][0])
        self.assertAlmostEqual(d["duration_s"], 10.0, delta=0.01)
        # a part that has fallen silent before its hit, or begins silent after it, is a hole in the cue (tail: 4 s of tone, 5 of nothing)
        code, d = run("join", FX["tail"], FX["key"], "--out", TMP / "j_hole.wav", "--lengths", "6,5", "--xfade", "1")
        self.assertEqual((code, len(d["warnings"])), (0, 2), d)
        self.assertIn("tail.wav goes quiet at 4.0 s and the next part comes in at 6.0: a hole of 2.0 s", d["warnings"][0])
        self.assertIn("key.wav starts with 4 s of silence", d["warnings"][1])
        code, d = run("join", FX["tail"], FX["tone330"], "--out", TMP / "j_hole2.wav", "--xfade", "1")
        self.assertIn("a hole of 4.0 s", d["warnings"][0])
        code, d = run("join", FX["tail"], FX["tone330"], "--out", TMP / "j_whole.wav", "--lengths", "3.5,3", "--xfade", "1")
        self.assertEqual((code, d["warnings"]), (0, []), d)
        code, d = run("join", FX["tone330"], FX["tone550"], "--out", TMP / "j_zero.wav", "--lengths", "4,4", "--xfade", "0")
        self.assertIn("--xfade must be above 0", d["error"])  # ffmpeg reads 0 as its default of 44,100 samples

    def test_join_whole_files_and_fade_out(self):
        dst = TMP / "join_whole.flac"
        code, d = run("join", FX["tone330"], FX["tone550"], "--out", dst, "--xfade", "2", "--fade-out", "1.5")
        self.assertEqual(code, 0, d)
        self.assertAlmostEqual(d["duration_s"], 6 + 6 - 2, delta=0.01)
        self.assertEqual(d["crossfade_centres_s"], [])
        self.assertLess(mean_volume(dst, 9.8, 10), mean_volume(dst, 7, 8) - 10)

    def test_join_errors(self):
        code, d = run("join", FX["tone330"], "--out", TMP / "j.wav")
        self.assertIn("two or more", d["error"])
        code, d = run("join", FX["tone330"], FX["tone550"], "--out", TMP / "j.wav", "--lengths", "3")
        self.assertIn("one value per file", d["error"])


@NEEDS_FFMPEG
class Loop(unittest.TestCase):
    maxDiff = None

    def test_bar_exact_loop_with_clean_seam_and_ogg_tags(self):
        dst = TMP / "loop_bars.wav"
        code, d = run("loop", FX["tone220"], "--out", dst, "--bars", "4", "--bpm", "120", "--ogg")
        self.assertEqual(code, 0, d)
        want = 4 * 4 * 60 / 120
        self.assertEqual(d["loop_length_s"], want)
        self.assertLess(abs(wav_seconds(dst) - want), 0.001)
        self.assertEqual(d["seam"]["verdict"], "clean")
        self.assertEqual((d["bars"], d["bpm"]), (4, 120.0))
        t = tags(d["ogg"])
        self.assertEqual(t.get("LOOPSTART"), "0")
        self.assertEqual(t.get("LOOPLENGTH"), str(int(want * 48000)))

    def test_three_four_and_offset_start(self):
        dst = TMP / "loop_34.wav"
        code, d = run("loop", FX["clicks"], "--out", dst, "--bars", "2", "--bpm", "90", "--beats-per-bar", "3",
                      "--start", "0.5", "--xfade", "0.5", "--rate", "44100")
        self.assertEqual(code, 0, d)
        want = 2 * 3 * 60 / 90
        self.assertLess(abs(wav_seconds(dst) - want), 0.001)
        self.assertEqual(d["source_window_s"], [0.5, round(0.5 + want + 0.5, 3)])

    def test_ogg_output_with_ogg_flag_tags_the_same_file(self):
        dst = TMP / "loop_direct.ogg"
        code, d = run("loop", FX["tone220"], "--out", dst, "--bars", "2", "--bpm", "120", "--ogg")
        self.assertEqual(code, 0, d)
        self.assertEqual(Path(d["ogg"]).resolve(), dst.resolve())
        t = tags(dst)
        self.assertEqual(t.get("LOOPLENGTH"), str(4 * 48000))
        self.assertAlmostEqual(run("measure", dst)[1]["files"][0]["duration_s"], 4.0, delta=0.01)

    def test_gen_provenance_tags_keep_loop_tags(self):
        dst = TMP / "loop_prov.ogg"
        code, d = run("loop", FX["tone220"], "--out", dst, "--bars", "2", "--bpm", "120", "--ogg")
        self.assertEqual(code, 0, d)
        meta = {"recipe": "acestep-xl-sft", "model": "ace-step-1.5-xl", "caption": "slow harp, 70 bpm", "lyrics": "[verse] la la"}
        w = mw.tag_take(dst, meta, 4102, "harp_s4102")
        self.assertEqual(w["MUSICWRIGHT_SEED"], "4102")
        t = tags(dst)
        self.assertEqual((t.get("MUSICWRIGHT_RECIPE"), t.get("MUSICWRIGHT_TAKE"), t.get("COMMENT")),
                         ("acestep-xl-sft", "harp_s4102", "slow harp, 70 bpm"))
        self.assertIn("la la", t.get("LYRICS", ""))
        self.assertEqual((t.get("LOOPSTART"), t.get("LOOPLENGTH"), mw.frames(dst)), ("0", str(4 * 48000), 4 * 48000))
        flac = TMP / "prov.flac"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "1", str(flac)], check=True)
        mw.tag_take(flac, meta, 7, "silent_s7")
        self.assertEqual(tags(flac).get("MUSICWRIGHT_MODEL"), "ace-step-1.5-xl")
        self.assertIsNone(mw.tag_take(FX["tone220"], meta, 7, "wav"))  # WAV is left alone

    def test_lossy_output_is_warned_and_the_ogg_comes_from_the_render(self):
        dst = TMP / "loop_lossy.mp3"
        code, d = run("loop", FX["tone220"], "--out", dst, "--bars", "2", "--bpm", "120", "--ogg")
        self.assertEqual((code, d["loop_samples"]), (0, 4 * RATE), d)
        self.assertIn(".mp3 pads both ends", d["warnings"][0])
        self.assertIn("mp3 pads both ends", d["seam"]["note"])
        self.assertEqual(frames_of(d["ogg"]), 4 * RATE)
        self.assertEqual(tags(d["ogg"]).get("LOOPLENGTH"), str(4 * RATE))
        code, d = run("loop", FX["tone220"], "--out", TMP / "loop_plain.wav", "--bars", "2", "--bpm", "120")
        self.assertEqual(d["warnings"], [])
        self.assertNotIn("note", d["seam"])

    def test_an_intro_and_its_loop_in_one_file(self):
        take = TMP / "intro_take.wav"  # noise: every sample is its own place in the take
        ff("-f", "lavfi", "-i", f"aevalsrc='0.4*(2*random(0)-1)':s={RATE}:d=16", "-c:a", "pcm_f32le", take)
        dst = TMP / "intro_loop.wav"
        code, d = run("loop", take, "--start", "5", "--intro-from", "1", "--bars", "3", "--bpm", "97", "--xfade", "0.5",
                      "--bits", "24", "--ogg", "--out", dst)
        self.assertEqual(code, 0, d)
        body, nx = round(3 * 4 * 60 / 97 * RATE), RATE // 2
        self.assertEqual((d["loop_points"]["start"], d["loop_points"]["length"], frames_of(dst)), (4 * RATE, body, 4 * RATE + body))
        # a WAV reader finds: one loop, forward, for ever, from its first sample to its last
        raw = dst.read_bytes()
        self.assertEqual(struct.unpack("<I", raw[4:8])[0] + 8, len(raw))
        at = raw.rindex(b"smpl")
        head = struct.unpack("<16I", raw[at + 4:at + 68])
        self.assertEqual((head[0], head[8], head[11:15]), (60, 1, (0, 4 * RATE, 4 * RATE + body - 1, 0)))
        self.assertEqual((tags(d["ogg"]).get("LOOPSTART"), tags(d["ogg"]).get("LOOPLENGTH")), (str(4 * RATE), str(body)))

        def samples(p):
            b = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-c:a", "pcm_f32le", "-"], capture_output=True, check=True).stdout
            return array("f", b)
        src, out = samples(take), samples(dst)
        # the first pass is the take itself up to the crossfade, whose last sample is the one before the loop's first: no jump back
        self.assertLess(max(abs(out[i] - src[RATE + i]) for i in range(0, 4 * RATE + body - nx, 11)), 1e-6)
        self.assertLess(abs(out[-1] - src[5 * RATE - 1]), 1e-4)
        s = run("seam", dst)[1]["files"][0]
        self.assertEqual((s["samples"], s["loop_points"]["start"], s["verdict"]), (body, 4 * RATE, "clean"))

    def test_an_intro_needs_room_and_a_file_that_holds_loop_points(self):
        for args, text in ((("--start", "5", "--intro-from", "5"), "before --start"), (("--start", "1", "--intro-from", "0"), "at least --xfade"),
                           (("--intro-from", "0"), "before --start")):
            code, d = run("loop", FX["tone220"], *args, "--bars", "2", "--bpm", "120", "--out", TMP / "intro_no.wav")
            self.assertEqual(code, 1, args)
            self.assertIn(text, d["error"], args)
        code, d = run("loop", FX["tone220"], "--start", "5", "--intro-from", "0", "--bars", "2", "--bpm", "120", "--out", TMP / "intro_no.mp3")
        self.assertEqual(code, 1, d)
        self.assertIn(".mp3 cannot hold loop points", d["error"])
        self.assertFalse((TMP / "intro_no.mp3").exists() or (TMP / "intro_no.wav").exists())

    def test_loop_points_follow_the_music(self):
        # in at 1 s, loop from 3 to 7 s of the take, at 44.1 kHz; master writes 48 kHz
        code, d = run("loop", FX["tone220"], "--start", "3", "--intro-from", "1", "--bars", "2", "--bpm", "120", "--xfade", "1",
                      "--rate", "44100", "--ogg", "--out", TMP / "points.wav")
        self.assertEqual((code, d["loop_points"]["start"], d["loop_points"]["length"]), (0, 88200, 176400), d)
        for src in ("points.wav", "points.ogg"):
            for ext in (".wav", ".ogg"):
                dst = TMP / f"points_{src[-3:]}{ext}"
                code, d = run("master", TMP / src, "--preset", "game-music", "--out", dst)
                self.assertEqual((code, mw.loop_points(dst)), (0, (96000, 288000)), d)
                self.assertEqual(run("seam", dst)[1]["files"][0]["samples"], 192000)
        for args, want in ((("--start", "1"), (44100, 220500)), (("--rate", "48000"), (96000, 288000)), (("--start", "2.5"), None), (("--end", "5"), None)):
            for ext in (".wav", ".ogg"):
                dst = TMP / f"points_cut{ext}"
                code, d = run("edit", TMP / "points.ogg", *args, "--out", dst)
                self.assertEqual((code, mw.loop_points(dst), len(d["warnings"])), (0, want, 0 if want else 1), (args, ext, d))
        code, d = run("master", TMP / "points.wav", "--preset", "game-music", "--out", TMP / "points.mp3")
        self.assertIn("cannot hold the loop points", d["warnings"][0])
        # tags left behind by another tool at another rate: said, and the whole file scored
        half = TMP / "points_half.ogg"
        ff("-i", TMP / "points.ogg", "-ar", "22050", *mw.vorbis_codec(), half)
        s = run("seam", half)[1]["files"][0]
        self.assertEqual(s["samples"], frames_of(half))
        self.assertIn("from another rate or length", s["note"])

    def test_an_ogg_is_as_long_as_its_music(self):
        # A loop that an engine plays as a whole file needs its length to the sample. Before 9.1 ffmpeg's own Vorbis encoder, the only one in
        # Homebrew's build, states the padding of its last block too; 9.1 copies a last packet whole, so writing tags made a file longer
        got, want = {}, {}

        def row(key, reply, f, start, end):  # the samples it states, those it decodes to, its loop points
            got[key] = reply.get("error") or (reply["warnings"], mw.frames(f), frames_of(f), mw.loop_points(f))
            want[key] = ([], end, end, (start, end))
        two_bars = ("--bars", "2", "--bpm", "97")
        for enc, has in (("own", lambda name: False), ("best", mw.has_encoder)):
            with mock.patch.object(mw, "has_encoder", has):
                for n, args in ((237526, two_bars), (41143, ("--start", "1", "--bars", "1", "--beats-per-bar", "2", "--bpm", "140", "--xfade", "0.1"))):
                    wav, ogg = TMP / f"{enc}_{n}.wav", TMP / f"{enc}_{n}.ogg"
                    row((enc, n, "loop"), run("loop", FX["tone220"], *args, "--ogg", "--out", wav)[1], ogg, 0, n)
                    mw.set_loop_points(wav, 0, n)
                    for cmd, extra in (("master", ("--peak", "-6")), ("edit", ()), ("monobass", ())):
                        dst = TMP / f"{enc}_{n}_{cmd}.ogg"
                        row((enc, n, cmd), run(cmd, wav, *extra, "--out", dst)[1], dst, 0, n)
                    tagged = mw.tag_take(ogg, {"recipe": "acestep-xl-sft"}, 7, "take_7")
                    row((enc, n, "gen's tags"), {"warnings": [] if tagged else ["not tagged"]}, ogg, 0, n)
                ogg = TMP / f"{enc}_intro.ogg"
                row((enc, "intro"), run("loop", FX["tone220"], "--start", "3", "--intro-from", "1", *two_bars, "--out", ogg)[1], ogg, 96000, 96000 + 237526)
        self.assertEqual(got, want)

    def test_an_ogg_whose_length_cannot_be_mended_is_named(self):
        ogg, warn, real = TMP / "padded.ogg", [], mw.ffmpeg
        ff("-f", "lavfi", "-i", "sine=220:r=48000", "-af", "atrim=end_sample=237568", *mw.vorbis_codec(), ogg)

        def before_5_1(args, check=True):
            return subprocess.CompletedProcess(args, 1, "", "Error setting option duration") if "-bsf:a" in args else real(args, check)
        with mock.patch.object(mw, "has_encoder", lambda name: False):
            with mock.patch.object(mw, "ffmpeg", before_5_1):
                mw.exact_ogg(ogg, 237526, warn)
                self.assertIn("padded.ogg is 42 samples longer than the music", " ".join(warn))
                with self.assertRaisesRegex(mw.MwError, "without changing its length"), mock.patch.object(mw, "frames", side_effect=[5, 6]):
                    mw.retag(ogg, {"LOOPSTART": 0})
            self.assertEqual((mw.frames(ogg), tags(ogg).get("LOOPSTART")), (237568, None))
            mw.exact_ogg(ogg, 237526, warn)
        self.assertEqual((mw.frames(ogg), frames_of(ogg), len(warn)), (237526, 237526, 1))

    def test_the_seam_of_an_ogg_under_a_second_is_read_right(self):
        # ffmpeg misreads an OGG that fits into one of its pages of 1 s: the clean seam of this loop scored 11, with a note on a wrong rate
        code, d = run("loop", FX["tone220"], "--start", "1", "--bars", "1", "--beats-per-bar", "2", "--bpm", "140", "--xfade", "0.1",
                      "--ogg", "--out", TMP / "short.wav")
        self.assertEqual((code, d["loop_samples"], d["seam"]["verdict"]), (0, 41143, "clean"), d)
        s = run("seam", d["ogg"])[1]["files"][0]
        self.assertEqual((s["samples"], s["verdict"], "note" in s), (41143, "clean", False), s)
        with mock.patch.object(mw, "frames", lambda p: 41271):  # another tool's OGG in one page: say that the verdict is not the file's
            s = run("seam", d["ogg"])[1]["files"][0]
        self.assertIn("decoded 41143 samples of a file that states 41271", s["note"])

    def test_the_input_is_never_overwritten(self):
        take = TMP / "take_to_keep.wav"
        shutil.copy(FX["tone220"], take)
        before = take.read_bytes()
        for args in (("loop", take, "--bars", "2", "--bpm", "120"), ("mix", take, FX["tone"]), ("diff", take, FX["tone"]),
                     ("edit", take, "--end", "2"), ("join", take, FX["tone"]), ("master", take), ("duck", take, "--under", FX["key"])):
            code, d = run(*args, "--out", take)
            self.assertEqual(code, 1, args)
            self.assertIn("is the input file itself", d["error"], args)
        for args in (("sheet", take, "--out", take), ("envelopes", take, "--json", take), ("stemcheck", take, FX["tone220"], "--json", take),
                     ("reverb", take, "--out", TMP / "room.wav", "--ir-out", take)):
            code, d = run(*args)
            self.assertEqual(code, 1, args)
            self.assertIn("is the input file itself", d["error"], args)
        self.assertEqual(take.read_bytes(), before)
        ogg = TMP / "take_to_keep.ogg"  # --ogg writes beside --out under its name: here, onto the take
        run("edit", FX["tone220"], "--out", ogg)
        before = ogg.read_bytes()
        code, d = run("loop", ogg, "--bars", "2", "--bpm", "120", "--ogg", "--out", TMP / "take_to_keep_too.wav")
        self.assertEqual(code, 0, d)
        code, d = run("loop", ogg, "--bars", "2", "--bpm", "120", "--ogg", "--out", TMP / "take_to_keep.wav")
        self.assertIn("is the input file itself", d.get("error", ""))
        self.assertEqual(ogg.read_bytes(), before)

    def test_window_loop_and_errors(self):
        dst = TMP / "loop_window.wav"
        code, d = run("loop", FX["tone220"], "--out", dst, "--start", "1", "--end", "7", "--xfade", "1")
        self.assertEqual(code, 0, d)
        self.assertLess(abs(wav_seconds(dst) - 5.0), 0.001)
        code, d = run("loop", FX["tone220"], "--out", dst, "--bars", "4")
        self.assertIn("--bars needs --bpm", d["error"])
        code, d = run("loop", FX["tone220"], "--out", dst, "--bars", "2", "--bpm", "120", "--end", "7")
        self.assertIn("not both", d["error"])  # --end was dropped without a word
        code, d = run("loop", FX["tone220"], "--out", dst, "--bars", "16", "--bpm", "60")
        self.assertIn("of source but the file is", d["error"])
        code, d = run("loop", FX["tone220"], "--out", dst, "--end", "2", "--xfade", "1.5")
        self.assertIn("longer than the crossfade", d["error"])

    def test_a_loop_up_to_the_end_of_the_file_keeps_every_sample(self):
        # the stated length is rounded to 1 ms, so every other file was refused for samples that it does not have
        dst = TMP / "loop_whole.wav"
        for rate, n in ((48000, 100017), (44100, 100003), (44100, 237526)):
            take = lavfi(f"sine=frequency=220:sample_rate={rate}", TMP / "audio" / f"odd_{n}.wav", af=f"atrim=end_sample={n}")
            fade = rate // 2
            for args, want in (((), n - fade), (("--end", mw.probe(take)["duration_s"]), n - fade), (("--start", "1", "--intro-from", "0"), n)):
                code, d = run("loop", take, "--xfade", "0.5", "--rate", rate, *args, "--out", dst)
                self.assertEqual((code, d.get("error"), frames_of(dst)), (0, None, want), (rate, n, args))
                self.assertEqual(d["loop_samples"], want - (rate if "--start" in args else 0))
                self.assertAlmostEqual(d["source_window_s"][1], n / rate, places=3)
        code, d = run("loop", take, "--xfade", "2", "--start", "1.5", "--out", dst)
        self.assertIn("longer than the crossfade", d["error"])

    def test_a_take_that_misses_the_last_sample_of_its_bars_still_loops(self):
        # 2 bars at 97 bpm and half a second end at sample 261,525.8; a program that rounds down writes one sample less than the loop needs
        for missing, error in ((1, None), (400, "of source but the file is")):
            take = lavfi(f"sine=frequency=220:sample_rate={RATE}", TMP / "audio" / f"short_{missing}.wav", af=f"atrim=end_sample={261526 - missing}")
            code, d = run("loop", take, "--bars", "2", "--bpm", "97", "--xfade", "0.5", "--out", TMP / "loop_short.wav")
            if error:
                self.assertIn(error, d["error"])
            else:
                self.assertEqual((code, d.get("loop_samples"), frames_of(TMP / "loop_short.wav")), (0, 237526, 237526), d)

    def test_a_loop_from_an_m4a_starts_where_the_take_starts(self):
        # with -ss before an M4A ffmpeg starts at its next frame: the loop began up to 21 ms late, or was refused for lack of samples
        wav = lavfi(f"aevalsrc='0.3*sin(2*PI*(200+40*t)*t)':s={RATE}:d=6", TMP / "audio" / "sweep.wav")
        ff("-i", wav, "-c:a", "aac", "-b:a", "192k", TMP / "audio" / "sweep.m4a")
        for args in (("--end", "4"), ("--start", "1", "--end", "5.5"), ("--start", "2", "--intro-from", "0", "--end", "5")):
            loops = []
            for src in (wav, TMP / "audio" / "sweep.m4a"):
                loops.append(TMP / f"loop_from_{Path(src).suffix[1:]}.wav")
                code, d = run("loop", src, *args, "--xfade", "0.5", "--out", loops[-1])
                self.assertEqual((code, d.get("error")), (0, None), (src, args))
            self.assertLess(run("diff", *loops, "--raw", "--out", TMP / "loop_from_diff.wav")[1]["residual_db"], -15, args)


@NEEDS_FFMPEG
class Seam(unittest.TestCase):
    def test_hard_cut_scores_high_and_crossfaded_loop_low(self):
        lp = TMP / "seam_loop.wav"
        run("loop", FX["tone220"], "--out", lp, "--bars", "2", "--bpm", "100")
        code, d = run("seam", FX["hardcut"], lp)
        self.assertEqual(code, 0, d)
        hard, soft = d["files"]
        self.assertGreater(hard["ratio"], 5)
        self.assertEqual(hard["verdict"], "audible seam likely")
        self.assertLessEqual(soft["ratio"], 2)
        self.assertEqual(soft["verdict"], "clean")
        self.assertGreater(hard["ratio"], 4 * max(soft["ratio"], 0.5))

    def test_loop_starting_on_a_hit_is_clean(self):
        code, d = run("seam", FX["kickloop"])
        self.assertEqual(code, 0, d)
        self.assertLess(abs(d["files"][0]["level_jump_db"]), 3, d)
        self.assertEqual(d["files"][0]["verdict"], "clean")

    def test_loop_cut_on_a_kick_over_a_swelling_bed_is_clean(self):
        # 0.1.1 still read this one as "check by ear" at 3.5 dB: the bed swells through the seam
        src = lavfi("aevalsrc='0.25*sin(2*PI*220*t)*(0.7+0.3*sin(2*PI*0.2*t))+0.15*sin(2*PI*329.63*t)"
                    "+0.5*exp(-25*mod(t,0.625))*sin(2*PI*70*t)':s=44100:d=40", TMP / "audio" / "kick_swell.wav", extra=("-ac", "2"))
        code, d = run("loop", src, "--start", "5", "--bars", "12", "--bpm", "96", "--xfade", "1.5", "--out", TMP / "kick_swell_loop.wav")
        self.assertEqual(code, 0, d)
        self.assertLess(abs(d["seam"]["level_jump_db"]), 2, d["seam"])
        self.assertEqual(d["seam"]["verdict"], "clean")

    def test_a_real_level_step_is_still_caught(self):
        step = lavfi(f"aevalsrc='if(lt(t,2),0.1,0.4)*sin(2*PI*220*t)':s={RATE}:d=4", TMP / "audio" / "step.wav")
        code, d = run("seam", step)
        self.assertEqual(code, 0, d)
        self.assertLess(d["files"][0]["level_jump_db"], -10, d)  # quiet head after a loud tail
        self.assertEqual(d["files"][0]["verdict"], "audible seam likely")

    def test_a_jump_on_the_right_only_is_found(self):
        # 220 Hz fits 4 s in whole periods, 220.2 Hz does not
        whole, cut = "0.3*sin(2*PI*220*t)", "0.3*sin(2*PI*220.2*t)"
        for pair, channel in (((whole, cut), 2), ((cut, whole), 1)):
            r = run("seam", stereo(*pair, f"seam_side{channel}.wav", d=4))[1]["files"][0]
            self.assertEqual((r["verdict"], r["channel"]), ("audible seam likely", channel), r)
            self.assertGreater(r["ratio"], 5)
            self.assertIn("waveform jumps", r["why"][0])
        # one hit in the middle of the right channel, which is empty at both ends: no gap, the left plays through
        r = run("seam", stereo(whole, "0.3*between(t,2,2.1)*sin(2*PI*900*t)", "seam_onehit.wav", d=4))[1]["files"][0]
        self.assertEqual((r["verdict"], r["channel"], r["gap_ms"]), ("clean", 1, 0.0), r)

    def test_a_short_gap_at_the_seam_is_found(self):
        bed = f"aevalsrc='0.2*sin(2*PI*220*t)+0.1*sin(2*PI*330*t)':s={RATE}:d=4"
        clean = lavfi(bed, TMP / "audio" / "gap0.wav")
        r = run("seam", clean)[1]["files"][0]
        self.assertEqual((r["verdict"], r["gap_ms"], r["why"], r["samples"], r["rate"]), ("clean", 0.0, [], 4 * RATE, RATE))
        gap = lavfi(bed.replace("='", "='lt(t,3.98)*(").replace("':s", ")':s"), TMP / "audio" / "gap20.wav")
        r = run("seam", gap)[1]["files"][0]
        self.assertAlmostEqual(r["gap_ms"], 20, delta=1)
        self.assertEqual(r["verdict"], "audible seam likely")
        self.assertIn("20 ms of silence at the seam", r["why"][0])
        padded = TMP / "gap_noinfo.mp3"  # an MP3 without the header that says how much padding to drop
        ff("-i", clean, "-c:a", "libmp3lame", "-q:a", "2", "-write_xing", "0", padded)
        r = run("seam", padded)[1]["files"][0]
        self.assertGreater(r["samples"], 4 * RATE)
        self.assertEqual(r["verdict"], "audible seam likely", r)

    def test_a_rest_that_the_music_has_inside_too_is_no_gap(self):
        r = run("seam", FX["clicks"])[1]["files"][0]  # 10 ms blips with 490 ms of rest between them, and at the end
        self.assertAlmostEqual(r["gap_ms"], 490, delta=2)
        self.assertEqual((r["verdict"], r["why"]), ("clean", []), r)
        # dry drums, cut on the beat: the level step at the seam is the one before every hit (was "audible seam likely")
        drums = lavfi(f"aevalsrc='0.5*exp(-60*mod(t,0.5))*sin(2*PI*90*mod(t,0.5))':s={RATE}:d=4", TMP / "audio" / "dry_drums.wav")
        r = run("seam", drums)[1]["files"][0]
        self.assertGreater(r["level_jump_db"], 20)
        self.assertEqual(r["verdict"], "check by ear", r)
        self.assertIn("may be the rest before the first hit", r["why"][0])
        code, d = run("seam", lavfi(f"anullsrc=r={RATE}", TMP / "audio" / "hush.wav", af="atrim=end=2"))
        self.assertIn("is silent", d["error"])

    def test_seam_converts_other_formats(self):
        fl = TMP / "seam_hard.flac"
        ff("-i", FX["hardcut"], "-c:a", "flac", fl)
        code, d = run("seam", fl)
        self.assertEqual(code, 0, d)
        self.assertEqual(d["files"][0]["verdict"], "audible seam likely")


@NEEDS_FFMPEG
class SeamBars(unittest.TestCase):
    def test_a_level_jump_is_read_against_the_bar_lines_inside(self):
        d = Path(tempfile.mkdtemp(prefix="mw_seambars_"))
        # every bar fades by half, so each bar line, the seam too, steps up by 6 dB
        lavfi("aevalsrc=exprs='0.5*sin(2*PI*220*t)*(1-0.5*mod(t,1))':d=4:s=44100", d / "same.wav")
        # level all through, and only the last bar fades: the seam stands alone
        lavfi("aevalsrc=exprs='0.5*sin(2*PI*220*t)*(1-0.5*max(0,t-3))':d=4:s=44100", d / "alone.wav")
        code, r = run("seam", d / "same.wav", d / "alone.wav", "--bars", "4")
        self.assertEqual(code, 0, r)
        same, alone = (f["bar_lines"] for f in r["files"])
        self.assertEqual((same["inside"], alone["inside"], alone["as_large_inside"]), (3, 3, 0))
        self.assertAlmostEqual(same["median_db"], same["seam_db"], delta=0.5)
        self.assertGreater(alone["seam_db"], 4)
        self.assertLess(alone["largest_db"], 1)
        self.assertNotIn("bar_lines", run("seam", d / "same.wav")[1]["files"][0])
        self.assertFalse(run("seam", d / "same.wav", "--bars", "1")[1]["ok"])
        self.assertFalse(run("seam", d / "same.wav", "--bars", "400")[1]["ok"])


class Duck(unittest.TestCase):
    def test_music_drops_under_the_key(self):
        dst = TMP / "ducked.wav"
        code, d = run("duck", FX["bed"], "--under", FX["key"], "--out", dst)
        self.assertEqual(code, 0, d)
        self.assertTrue(dst.is_file())
        self.assertFalse(d["remuxed_video"])
        low = "lowpass=f=500,lowpass=f=500,lowpass=f=500"  # keep the 220 Hz music, drop the 3 kHz key
        free = mean_volume(dst, 1, 3, low)
        ducked = mean_volume(dst, 5, 7, low)
        self.assertLess(ducked, free - 3, (free, ducked))
        self.assertGreater(mean_volume(dst, 5, 7, "highpass=f=2000,highpass=f=2000"), -40)  # the key is still there

    def test_short_key_keeps_the_music_length_and_stem_returns_music_alone(self):
        short_key = TMP / "short_key.wav"
        ff("-i", FX["key"], "-af", "atrim=end=6", short_key)  # loud from 4 s, ends at 6 s; the bed lasts 10 s
        code, d = run("duck", FX["bed"], "--under", short_key, "--out", TMP / "duck_long.wav")
        self.assertEqual(code, 0, d)
        self.assertAlmostEqual(d["duration_s"], 10.0, delta=0.05)
        stem = TMP / "duck_stem.wav"
        code, d = run("duck", FX["bed"], "--under", FX["key"], "--out", stem, "--stem")
        self.assertEqual(code, 0, d)
        self.assertIn("alone", d["returns"])
        self.assertLess(mean_volume(stem, 5, 7, "highpass=f=2000,highpass=f=2000"), -60)  # no key in the stem
        self.assertLess(mean_volume(stem, 5, 7), mean_volume(stem, 1, 3) - 3)  # but the music still ducks

    def test_carve_dips_the_speech_band_under_the_key_and_nowhere_else(self):
        hiss = lavfi(f"anoisesrc=r={RATE}:c=pink:a=0.3:d=10:s=3", TMP / "audio" / "hiss.wav")
        band = {f: f"bandpass=f={f}:t=o:w=0.2,bandpass=f={f}:t=o:w=0.2" for f in (200, 1700, 8000)}
        for carve, at in ((0, 0), (9, -8.7), (15, -14.2)):
            dst = TMP / f"carve{carve}.wav"
            code, d = run("duck", hiss, "--under", FX["key"], "--ratio", "1", "--carve", str(carve), "--stem", "--out", dst)
            self.assertEqual((code, d.get("settings", {}).get("carve_db")), (0, carve), d)
            for f, want in ((200, 0), (1700, at), (8000, 0)):
                got = mean_volume(dst, 5, 7, band[f]) - mean_volume(hiss, 5, 7, band[f])
                self.assertAlmostEqual(got, want, delta=1.0, msg=(carve, f))
                self.assertAlmostEqual(mean_volume(dst, 1, 3, band[f]), mean_volume(hiss, 1, 3, band[f]), delta=0.2, msg=(carve, f))  # silence: untouched
            self.assertEqual(frames_of(dst), 10 * RATE)
        for bad in ("-1", "25", "nan"):
            code, d = run("duck", hiss, "--under", FX["key"], f"--carve={bad}", "--out", TMP / "no.wav")
            self.assertEqual((code == 0, d["ok"]), (False, False), bad)
            self.assertIn("0 to 24", d["error"])

    def test_the_end_of_the_music_is_not_lost(self):
        # sidechaincompress stops with either side and drops what it holds of the other: a second or so of a FLAC, another amount in each run
        music, quiet = TMP / "audio" / "bed.flac", lavfi(f"anullsrc=r={RATE}:cl=mono:d=12", TMP / "audio" / "quiet.wav")
        ff("-i", FX["bed"], "-af", "atrim=end_sample=300017", "-c:a", "flac", music)
        for i in range(3):
            for dst, args, want in ((TMP / "duck_end_stem.wav", ("--stem",), 300017), (TMP / "duck_end_mix.wav", (), 12 * RATE)):
                code, d = run("duck", music, "--under", quiet, "--music-gain", "0", *args, "--out", dst)
                self.assertEqual((code, frames_of(dst)), (0, want), (i, args, d))
                self.assertAlmostEqual(mean_volume(dst, 6.2, 6.25), mean_volume(music, 6.2, 6.25), delta=0.2, msg=(i, args))

    def test_video_is_remuxed(self):
        dst = TMP / "ducked.mp4"
        code, d = run("duck", FX["bed"], "--under", FX["video"], "--out", dst, "--music-gain", "-6")
        self.assertEqual(code, 0, d)
        self.assertTrue(d["remuxed_video"])
        self.assertEqual(d["settings"]["music_gain_db"], -6)
        p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "json", str(dst)],
                           capture_output=True, text=True)
        kinds = sorted(s["codec_type"] for s in json.loads(p.stdout)["streams"])
        self.assertEqual(kinds, ["audio", "video"])

    def streams(self, path):
        p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "json", str(path)],
                           capture_output=True, text=True)
        return sorted((s["codec_type"], s["codec_name"]) for s in json.loads(p.stdout)["streams"])

    def test_every_video_ending_keeps_the_picture_or_is_refused(self):
        # .m4v and .webm were written as sound only, with ok true
        code, d = run("duck", FX["bed"], "--under", FX["video"], "--out", TMP / "ducked.m4v")
        self.assertEqual((code, d["remuxed_video"]), (0, True), d)
        self.assertEqual(self.streams(TMP / "ducked.m4v"), [("audio", "aac"), ("video", "mpeg4")])
        if mw.has_encoder("libvpx") and mw.has_encoder("libopus"):
            clip = TMP / "clip.webm"
            ff("-i", FX["video"], "-t", "3", "-c:v", "libvpx", "-c:a", "libopus", clip)
            code, d = run("duck", FX["bed"], "--under", clip, "--out", TMP / "ducked.webm")
            self.assertEqual((code, d["remuxed_video"]), (0, True), d)
            self.assertEqual(self.streams(TMP / "ducked.webm"), [("audio", "opus"), ("video", "vp8")])
        code, d = run("duck", FX["bed"], "--under", FX["video"], "--out", TMP / "ducked.avi")
        self.assertEqual(code, 1, d)
        self.assertIn("cannot copy the picture into .avi", d["error"])
        self.assertFalse((TMP / "ducked.avi").exists())

    def test_a_film_without_sound_and_a_key_with_a_cover(self):
        mute = TMP / "mute.mp4"
        ff("-i", FX["video"], "-an", "-c:v", "copy", mute)
        code, d = run("duck", FX["bed"], "--under", mute, "--out", TMP / "no_key.mp4")
        self.assertEqual(code, 1)
        self.assertIn("mute.mp4 has no sound to duck under", d["error"])
        self.assertIn("-map 0:v -map 1:a", d["error"])
        cover = TMP / "cover.m4a"  # the picture in a tagged voice file is a video stream, but no film
        ff("-i", FX["key"], "-f", "lavfi", "-i", "color=red:size=64x64:rate=1:duration=1", "-map", "0:a", "-map", "1:v",
           "-c:a", "aac", "-c:v", "png", "-disposition:v:0", "attached_pic", cover)
        code, d = run("duck", FX["bed"], "--under", cover, "--out", TMP / "voice_cover.wav")
        self.assertEqual((code, d["remuxed_video"]), (0, False), d)
        code, d = run("duck", FX["bed"], "--under", cover, "--out", TMP / "voice_cover.mp4")
        self.assertEqual((code, d["remuxed_video"]), (0, False), d)


@NEEDS_FFMPEG
class Mix(unittest.TestCase):
    def test_layers_offsets_gains_and_stems(self):
        dst, sd = TMP / "mix" / "a" / "mix.wav", TMP / "mix" / "stems"
        code, d = run("mix", FX["tone330"], FX["tone550"], "--offsets", "0,4", "--gains", "0,-6", "--out", dst, "--stems", sd)
        self.assertEqual(code, 0, d)
        self.assertAlmostEqual(d["duration_s"], 10.0, delta=0.01)  # 550 Hz starts at 4 s and lasts 6 s
        self.assertAlmostEqual(mw.probe(dst)["duration_s"], 10.0, delta=0.01)
        self.assertEqual([Path(s).name for s in d["stems"]], ["01_tone330.wav", "02_tone550.wav"])
        bp = "bandpass=f=550:width_type=q:w=8,bandpass=f=550:width_type=q:w=8"
        self.assertLess(mean_volume(dst, 1, 3, bp), -45)  # the second layer is silent before its offset
        self.assertGreater(mean_volume(dst, 5, 6, bp), -40)
        a330 = mean_volume(d["stems"][0], 1, 3)
        a550 = mean_volume(d["stems"][1], 5, 6)
        self.assertAlmostEqual(a330 - a550, 6.0, delta=0.3)  # -6 dB gain
        for s in d["stems"]:
            self.assertAlmostEqual(mw.probe(s)["duration_s"], 10.0, delta=0.01)  # stems are aligned to the mix

    def test_pan_length_and_negative_offset(self):
        dst = TMP / "mix_pan.wav"
        code, d = run("mix", FX["tone330"], "--pans", "-1", "--offsets", "-2", "--length", "3", "--out", dst)
        self.assertEqual(code, 0, d)
        self.assertAlmostEqual(d["duration_s"], 3.0, delta=0.01)
        left = mean_volume(dst, 0.5, 2.5, "pan=mono|c0=c0")
        right = mean_volume(dst, 0.5, 2.5, "pan=mono|c0=c1")
        self.assertLess(right, left - 40)
        code, d = run("mix", FX["tone330"], FX["tone"], "--length", "first", "--out", TMP / "mix_first.wav")
        self.assertAlmostEqual(d["duration_s"], 6.0, delta=0.01)

    def test_hot_sum_is_scaled_and_errors_fail_soft(self):
        code, d = run("mix", FX["bed"], FX["bed"], FX["bed"], FX["bed"], "--gains", "6,6,6,6", "--out", TMP / "mix_hot.wav")
        self.assertEqual(code, 0, d)
        self.assertLess(d["scaled_db"], 0)
        self.assertTrue(d["warnings"])
        self.assertLessEqual(d["measure"]["true_peak_dbtp"], -0.5)
        code, d = run("mix", FX["tone"], FX["tone330"], "--gains", "1", "--out", TMP / "x.wav")
        self.assertIn("one value per file", d["error"])
        code, d = run("mix", FX["tone"], "--pans", "2", "--out", TMP / "x.wav")
        self.assertIn("-1 (left)", d["error"])


@NEEDS_FFMPEG
class PulseAndAnswer(unittest.TestCase):
    def test_click_track_is_steady_and_scattered_clicks_are_not(self):
        free = TMP / "audio" / "free_clicks.wav"
        times = [0.3, 0.9, 2.4, 2.7, 4.6, 5.1, 7.3, 7.6, 8.0, 10.2, 11.5, 13.9, 14.3, 16.8, 17.0, 19.4]
        with wave.open(str(free), "wb") as w:  # clicks at irregular times, as a free-time solo would leave them
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            frames = bytearray(2 * RATE * 20)
            for t in times:
                for i in range(int(0.01 * RATE)):
                    v = int(26000 * mw.math.sin(2 * mw.math.pi * 1000 * i / RATE))
                    j = 2 * (int(t * RATE) + i)
                    frames[j:j + 2] = v.to_bytes(2, "little", signed=True)
            w.writeframes(bytes(frames))
        code, d = run("pulse", FX["clicks"], free)
        self.assertEqual(code, 0, d)
        steady, loose = d["files"]
        self.assertEqual(steady["pulse"], "steady", steady)
        self.assertAlmostEqual(steady["tempo_bpm"], 120, delta=2)
        self.assertLess(steady["grid_deviation"], 0.05)
        self.assertLess(steady["ioi_cv"], 0.1)
        self.assertNotEqual(loose["pulse"], "steady", loose)
        self.assertGreater(loose["ioi_cv"], 0.5)
        self.assertGreater(steady["onset_rise_db"], 10)

    def test_adaptive_threshold_keeps_quiet_intro_hits(self):
        # Lerch sec. 9.3.2: a global threshold set by a loud section misses a quiet intro's hits
        env = []
        for beat in range(40):
            rise = 3.0 if beat < 20 else 30.0
            env += [-40.0 + (rise if beat >= 20 else 0)] * 45 + [-40.0 + rise + (rise if beat >= 20 else 0)] * 5
        _, glob = mw.onsets_from_env(env)
        _, adap = mw.onsets_from_env(env, threshold="adaptive")
        quiet = lambda hits: sum(1 for h in hits if h < 20 * 50)
        self.assertLess(quiet(glob), 5)
        self.assertGreaterEqual(quiet(adap), 18)
        self.assertGreaterEqual(len(adap) - quiet(adap), 18)

    def test_key_relation(self):
        self.assertEqual(mw.key_relation("C major", "A minor"), "relative")
        self.assertEqual(mw.key_relation("A minor", "C major"), "relative")
        self.assertEqual(mw.key_relation("D minor", "D major"), "parallel")
        self.assertEqual(mw.key_relation("C major", "G major"), "fifth")
        self.assertIsNone(mw.key_relation("C major", "F# major"))

    def test_curve_ranks_the_take_that_follows_the_shape(self):
        a = TMP / "audio"
        rise = lavfi(f"aevalsrc='0.5*(t/20)*sin(2*PI*220*t)':s={RATE}:d=20", a / "rise.wav")
        flat = lavfi(f"aevalsrc='0.2*sin(2*PI*220*t)':s={RATE}:d=20", a / "flat.wav")
        code, d = run("curve", flat, rise, "--shape", "0:-40,end:-14")
        self.assertEqual(code, 0, d)
        first, second = d["takes"]
        self.assertTrue(first["file"].endswith("rise.wav"), d)
        self.assertLess(first["rms_error_lu"], 3, first)
        self.assertGreater(second["rms_error_lu"], 5, second)
        self.assertGreater(first["correlation"], 0.9, first)
        code, d = run("curve", rise, "--shape", "0:-40")
        self.assertNotEqual(code, 0, d)  # one point is no shape
        code, d = run("curve", rise, "--shape", "0:-40,10:-30,50%:-20,end:-14")
        self.assertEqual(code, 0, d)  # 50% of 20 s lands on 10 s: a step, no zero-length span
        self.assertTrue(all(x["to_s"] > x["from_s"] for x in d["takes"][0]["spans"]), d)
        self.assertEqual(d["warnings"], [])
        # a shape written for a 40 s cue: its first 20 s ask for half the rise, not for all of it by the take's end
        code, d = run("curve", rise, "--shape", "0:-40,40:0", "--absolute")
        code, want = run("curve", rise, "--shape", "0:-40,20:-20", "--absolute")
        self.assertEqual(d["takes"][0]["rms_error_lu"], want["takes"][0]["rms_error_lu"], d)
        self.assertIn("runs to 40 s but rise.wav lasts 20 s", d["warnings"][0])

    def test_swelling_tone_has_no_pulse(self):
        # 0.1.1 called this "steady" at 120 bpm: the envelope's ripple on the rise read as onsets
        swell = lavfi(f"aevalsrc='0.3*sin(2*PI*196*t)*(0.6+0.4*sin(2*PI*0.1*t))':s={RATE}:d=27", TMP / "audio" / "swell.wav")
        code, d = run("pulse", swell)
        self.assertEqual(code, 0, d)
        row = d["files"][0]
        self.assertLess(row["onset_rise_db"], 1, row)
        self.assertEqual(row["pulse"], "none", row)
        self.assertIsNone(row["tempo_bpm"], row)  # no beat, so no tempo beside "none"
        self.assertIsNone(row["grid_deviation"], row)

    def test_answer_tells_a_reply_from_a_double(self):
        a = TMP / "audio"
        lead = lavfi(f"aevalsrc='if(lt(mod(t,2),1),0.5*sin(2*PI*440*t),0)':s={RATE}:d=10", a / "lead.wav")
        reply = lavfi(f"aevalsrc='if(gte(mod(t,2),1),0.5*sin(2*PI*660*t),0)':s={RATE}:d=10", a / "reply.wav")
        double = lavfi(f"aevalsrc='if(lt(mod(t,2),1),0.5*sin(2*PI*660*t),0)':s={RATE}:d=10", a / "double.wav")
        code, d = run("answer", reply, "--lead", lead)
        self.assertEqual(code, 0, d)
        self.assertGreater(d["rests_minus_under_db"], 20)
        self.assertTrue(d["shape"].startswith("answers"), d)
        self.assertAlmostEqual(d["lead_active_share"], 0.5, delta=0.05)
        code, d = run("answer", double, "--lead", lead)
        self.assertLess(d["rests_minus_under_db"], -20)
        self.assertTrue(d["shape"].startswith("doubles"), d)
        code, d = run("answer", FX["tone"], "--lead", TMP / "audio" / "missing.wav")
        self.assertFalse(d["ok"])


def stereo(expr_l, expr_r, name, d=6):
    """A stereo test file from two aevalsrc expressions (left|right)."""
    return lavfi(f"aevalsrc='{expr_l}|{expr_r}':s={RATE}:d={d}", TMP / "audio" / name)


def flag_codes(row):
    return [f["code"] for f in row["flags"]]


@NEEDS_FFMPEG
class MixCheck(unittest.TestCase):
    """mixcheck flags: each has a file that must raise it and one that must not."""

    @classmethod
    def setUpClass(cls):
        s = "sin(2*PI*{}*t)"
        cls.inphase = stereo("0.3*" + s.format(440), "0.3*" + s.format(440), "inphase.wav")
        cls.antiphase = stereo("0.3*" + s.format(440), "-0.3*" + s.format(440), "antiphase.wav")
        cls.lowwide = stereo(f"0.3*{s.format(60)}+0.2*{s.format(1000)}", f"-0.3*{s.format(60)}+0.2*{s.format(1000)}", "lowwide.wav")
        both = lambda e, n: stereo(e, e, n)  # noqa: E731
        cls.flute_drone = both(f"0.3*{s.format(110)}+0.3*{s.format(880)}", "flute_drone.wav")
        cls.flute = both("0.3*" + s.format(880), "flute.wav")
        cls.muddy = both(f"0.12*{s.format(100)}+0.4*{s.format(350)}+0.12*{s.format(1000)}", "muddy.wav")
        cls.muddy_solo = both(f"0.4*{s.format(450)}+0.12*{s.format(1000)}", "muddy_solo.wav")
        cls.bright = both(f"0.1*{s.format(500)}+0.3*{s.format(3000)}", "bright.wav")
        cls.dull = both("0.3*" + s.format(500), "dull.wav")
        cls.bursts = both(f"if(lt(mod(t,1),0.05),0.9,0.03)*{s.format(1000)}", "bursts.wav")
        cls.steady100 = stereo("0.3*" + s.format(1000), "0.3*" + s.format(1000), "steady100.wav", d=100)
        cls.swell100 = stereo(f"0.01*pow(10,t/50)*{s.format(1000)}", f"0.01*pow(10,t/50)*{s.format(1000)}", "swell100.wav", d=100)

    def check(self, *files, lowest=None):
        code, d = run("mixcheck", *files, *(["--lowest", lowest] if lowest else []))
        self.assertEqual(code, 0, d)
        return d["files"]

    def test_mono_file_reads_like_measure(self):
        # loudness and true peak come from the file as it is, not after the stereo upmix (3 dB apart on 9.0.1)
        mono = lavfi(f"aevalsrc='0.3*sin(2*PI*440*t)':s={RATE}:d=6", TMP / "audio" / "mono440.wav")
        row, = self.check(mono)
        code, m = run("measure", mono)
        self.assertEqual(code, 0, m)
        m = m["files"][0] if "files" in m else m
        self.assertAlmostEqual(row["lufs_i"], m["lufs_i"], delta=0.3)
        self.assertAlmostEqual(row["true_peak_dbtp"], m["true_peak_dbtp"], delta=0.3)

    def test_a_mix_that_leans_to_one_side(self):
        s = "sin(2*PI*{}*t)"
        left = stereo("0.5*" + s.format(440), "0.2*" + s.format(300), "left.wav")
        hat = stereo(f"0.3*{s.format(440)}", f"0.3*{s.format(440)}+0.06*{s.format(9000)}", "hat.wav")
        faint = stereo(f"0.3*{s.format(440)}", f"0.3*{s.format(440)}+0.006*{s.format(9000)}", "faint.wav")
        near = stereo("0.3*" + s.format(440), "0.25*" + s.format(440), "near.wav")
        one = stereo("0.3*" + s.format(440), "0", "one.wav")
        rows = self.check(left, hat, faint, near, one, self.inphase)
        self.assertEqual(["LEAN" in flag_codes(r) for r in rows], [True, True, False, False, True, False])
        self.assertAlmostEqual(rows[0]["stereo"]["lean_db"], -8.0, delta=0.1)
        self.assertIn("left side is 8.0 dB louder", next(f["says"] for f in rows[0]["flags"] if f["code"] == "LEAN"))
        self.assertIn("6000-24000 Hz", next(f["says"] for f in rows[1]["flags"] if f["code"] == "LEAN"))
        self.assertIsNone(rows[2]["stereo"]["lean_bands_db"]["high"])
        self.assertEqual((rows[4]["stereo"]["lean_db"], rows[5]["stereo"]["lean_db"]), (-60.0, 0.0))
        code, d = run("edit", left, "--lean", "auto", "--out", TMP / "audio" / "evened.wav")
        self.assertEqual((code, d["lean_removed_db"]), (0, -8.0), d)
        self.assertIn("low now lean the other way", " ".join(d["warnings"]))
        self.assertIn("re-roll", next(f["try"] for f in rows[0]["flags"] if f["code"] == "LEAN"))
        whole = stereo(f"0.5*{s.format(440)}+0.2*{s.format(90)}", f"0.3*{s.format(440)}+0.12*{s.format(90)}", "whole.wav")
        self.assertIn("--lean auto", next(f["try"] for f in self.check(whole)[0]["flags"] if f["code"] == "LEAN"))
        code, d = run("edit", whole, "--lean", "auto", "--out", TMP / "audio" / "whole_even.wav")
        self.assertEqual((code, d["lean_removed_db"], d["warnings"]), (0, -4.4, []), d)
        self.assertAlmostEqual(self.check(TMP / "audio" / "evened.wav")[0]["stereo"]["lean_db"], 0.0, delta=0.1)
        code, d = run("edit", hat, "--lean", "3", "--out", TMP / "audio" / "turned.wav")
        self.assertAlmostEqual(self.check(TMP / "audio" / "turned.wav")[0]["stereo"]["lean_db"], self.check(hat)[0]["stereo"]["lean_db"] - 3, delta=0.15)
        mono = lavfi(f"aevalsrc='0.3*sin(2*PI*440*t)':s={RATE}:d=3", TMP / "audio" / "leanmono.wav")
        for src, value in ((one, "auto"), (mono, "auto"), (left, "nan"), (left, "x"), (left, "20")):
            code, d = run("edit", src, "--lean", value, "--out", TMP / "audio" / "no.wav")
            self.assertNotEqual(code, 0, (value, d))

    def test_lean_when_a_side_rests_or_changes(self):
        tone = "0.3*sin(2*PI*440*t)"
        rest = stereo(f"{tone}*gte(t\\,3)", tone, "rest.wav")  # the left side is silent for the first half
        self.assertAlmostEqual(self.check(rest)[0]["stereo"]["lean_db"], 3.0, delta=0.1)
        swap = stereo(f"{tone}*(1-0.5*lt(t\\,3))", f"{tone}*(1-0.5*gte(t\\,3))", "swap.wav")
        self.assertAlmostEqual(self.check(swap)[0]["stereo"]["lean_db"], 0.0, delta=0.1)
        for part, lean in ((("--end", "3"), 6.0), (("--start", "3"), -6.0)):
            code, d = run("edit", swap, *part, "--lean", "auto", "--out", TMP / "audio" / "part.wav")
            self.assertEqual((code, d["lean_removed_db"]), (0, lean), d)
            self.assertAlmostEqual(self.check(TMP / "audio" / "part.wav")[0]["stereo"]["lean_db"], 0.0, delta=0.1)

    def test_mono_loss_and_wide_lows(self):
        inph, anti, low = self.check(self.inphase, self.antiphase, self.lowwide)
        self.assertGreater(inph["stereo"]["correlation"], 0.95)
        self.assertNotIn("MONO-LOSS", flag_codes(inph))
        self.assertLess(anti["stereo"]["correlation"], -0.95)
        self.assertIn("MONO-LOSS", flag_codes(anti))
        self.assertLess(low["stereo"]["low_correlation"], -0.9)
        self.assertIn("LOW-WIDE", flag_codes(low))
        self.assertNotIn("LOW-WIDE", flag_codes(inph))

    def test_below_range_finds_a_drone_under_a_solo(self):
        drone, solo = self.check(self.flute_drone, self.flute, lowest="C4")
        self.assertIn("BELOW-RANGE", flag_codes(drone))
        self.assertGreater(drone["below_lowest"]["level_db"], -15)
        self.assertNotIn("BELOW-RANGE", flag_codes(solo))
        self.assertLess(solo["below_lowest"]["level_db"], -30)
        self.assertNotIn("below_lowest", self.check(self.flute)[0])

    def test_muddy_needs_a_bass_part_and_bright_needs_presence(self):
        mud, solo, bright, dull = self.check(self.muddy, self.muddy_solo, self.bright, self.dull)
        self.assertIn("MUDDY", flag_codes(mud))
        self.assertGreater(solo["lowmid_excess_db"], 3)  # the excess is there, but there is no bass part to muddy
        self.assertNotIn("MUDDY", flag_codes(solo))
        self.assertIn("BRIGHT", flag_codes(bright))
        self.assertNotIn("BRIGHT", flag_codes(dull))

    def test_over_limited_and_flat(self):
        steady, bursts = self.check(self.steady100, self.bursts)
        self.assertLess(steady["plr_db"], 8)
        self.assertIn("OVER-LIMITED", flag_codes(steady))
        self.assertGreater(bursts["plr_db"], 8)
        self.assertNotIn("OVER-LIMITED", flag_codes(bursts))
        self.assertIn("FLAT", flag_codes(steady))
        self.assertLess(steady["contour"]["spread_lu"], 1)
        swell = self.check(self.swell100)[0]
        self.assertNotIn("FLAT", flag_codes(swell))
        self.assertGreater(swell["contour"]["spread_lu"], 10)
        self.assertGreater(swell["contour"]["loudest_10s_at_s"], 80)
        self.assertEqual(len(swell["contour"]["by_tenth_lufs"]), 10)
        self.assertEqual(swell["contour"]["by_tenth_lufs"], sorted(swell["contour"]["by_tenth_lufs"]))

    def test_other_rates_and_part_second_lengths(self):
        a = TMP / "audio"
        r44 = lavfi("sine=frequency=440:sample_rate=44100:duration=6.3", a / "r44.wav", extra=("-ac", "2"))
        r8 = str(a / "r8.flac")
        ff("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=8000:duration=5", "-c:a", "flac", r8)
        for row in self.check(r44, r8):
            self.assertAlmostEqual(row["lufs_i"], -21.0, delta=1.5, msg=row)

    def test_retries_on_the_best_input_abort(self):
        # static ffmpeg 7.0.2 aborts on a part-second 48 kHz stream; simulate it and check the padded retry
        part = lavfi("sine=frequency=440:sample_rate=44100:duration=3.5", TMP / "audio" / "part35.wav", extra=("-ac", "2"))
        real, calls = mw.ffmpeg, []

        def flaky(args, check=True):
            calls.append(args)
            if "-filter_complex" in args and len(calls) == 1:
                return subprocess.CompletedProcess(args, -6, "", "Assertion best_input >= 0 failed at src/fftools/ffmpeg_filter.c:1923")
            return real(args, check)
        for f in (FX["tone"], part):
            want = self.check(f)[0]
            calls.clear()
            mw.ffmpeg = flaky
            try:
                got = self.check(f)[0]
            finally:
                mw.ffmpeg = real
            self.assertEqual(len(calls), 4)  # failed pass, padded copy, measured pass, loudness of the original
            self.assertTrue(any("apad" in " ".join(c) for c in calls))
            # loudness and length come from the original, not the padded copy (0.1.2 read 3.5 s as 4 and lower)
            for k in ("duration_s", "lufs_i", "true_peak_dbtp", "plr_db"):
                self.assertEqual(got[k], want[k], (f, k))
            if f == FX["tone"]:
                self.assertEqual(got, want)
        self.assertAlmostEqual(want["duration_s"], 3.5, delta=0.01)

    def test_compare_reports_both_and_the_gap(self):
        code, d = run("compare", FX["tone"], FX["bed"])
        self.assertEqual(code, 0, d)
        self.assertAlmostEqual(d["take_minus_ref"]["lufs_i"], d["take"]["lufs_i"] - d["ref"]["lufs_i"], delta=0.11)
        self.assertLess(d["take_minus_ref"]["lufs_i"], -4)  # the bed is 6 dB hotter, a little less after K-weighting
        self.assertEqual(set(d["take_minus_ref"]["bands_db"]), {b for b, _, _ in mw.MIX_BANDS})
        code, d = run("compare", FX["tone"], TMP / "audio" / "missing.wav")
        self.assertFalse(d["ok"])


@NEEDS_FFMPEG
class FixesAndPreviews(unittest.TestCase):
    def test_preview_matches_loudness_blind_and_phone(self):
        out = TMP / "previews"
        code, d = run("preview", FX["tone"], FX["bed"], "--out", out, "--lufs", "-20")
        self.assertEqual(code, 0, d)
        levels = [mw.measure_file(p["preview"])["lufs_i"] for p in d["previews"]]
        self.assertAlmostEqual(levels[0], levels[1], delta=0.3)
        self.assertAlmostEqual(levels[0], -20, delta=0.5)
        code, d = run("preview", FX["tone"], FX["bed"], "--out", out / "blind", "--blind", "--seed", "1")
        names = sorted(Path(p["preview"]).name for p in d["previews"])
        self.assertEqual(names, ["take_A.wav", "take_B.wav"])
        self.assertEqual(Path(d["key_file"]).resolve(), (out / "blind_blind_key.json").resolve())  # not in the folder the listener opens
        self.assertEqual(sorted(p.name for p in (out / "blind").iterdir()), ["take_A.wav", "take_B.wav"])
        key = json.loads(Path(d["key_file"]).read_text(encoding="utf-8"))
        self.assertEqual(sorted(Path(v).name for v in key.values()), ["bed.wav", "tone.wav"])
        self.assertNotIn("source_lufs", d["previews"][0])  # nothing in the reply gives the order away
        wide = stereo("0.3*sin(2*PI*440*t)", "0.1*sin(2*PI*660*t)", "pv_wide.wav")
        code, d = run("preview", wide, "--out", out / "phone", "--as", "phone")
        self.assertEqual(code, 0, d)
        p = d["previews"][0]["preview"]
        self.assertLess(mean_volume(p, 1, 5, "pan=mono|c0=c0-c1"), -80)  # mono
        code, d = run("preview", FX["tone"], "--out", out / "quiet", "--as", "quiet", "--lufs", "-20")
        self.assertAlmostEqual(mw.measure_file(d["previews"][0]["preview"])["lufs_i"], -40, delta=0.5)

    def test_reverb_tail_rings_after_the_dry_stops(self):
        src = stereo("0.3*sin(2*PI*440*t)*lt(t,1)", "0.3*sin(2*PI*440*t)*lt(t,1)", "rv_src.wav")
        dst, ir = TMP / "rv" / "wet.wav", TMP / "rv" / "ir.wav"
        code, d = run("reverb", src, "--out", dst, "--seconds", "1.5", "--wet", "0.3", "--ir-out", ir)
        self.assertEqual(code, 0, d)
        self.assertTrue(0.6 < d["rt60_s"] < 2.0, d["rt60_s"])
        self.assertTrue(ir.exists())
        near, late = mean_volume(dst, 1.1, 1.3), mean_volume(dst, 2.2, 2.4)
        self.assertGreater(near, -50)  # the tail is audible after the tone stops
        self.assertGreater(near - late, 10)  # and it decays
        self.assertLess(mean_volume(dst, 2.62, 2.7), -70)  # to silence, not a cut
        code, d2 = run("reverb", src, "--out", TMP / "rv" / "again.wav", "--seconds", "1.5", "--wet", "0.3")
        self.assertEqual(d2["rt60_s"], d["rt60_s"])  # same seed, same room

    def test_monobass_centres_the_lows_and_leaves_the_rest(self):
        # the bass in the left channel only (correlation 0): folded, it sits in both. Pure anti-phase bass would vanish instead
        src = stereo("0.3*sin(2*PI*60*t)+0.2*sin(2*PI*1000*t)", "0.2*sin(2*PI*1000*t)", "mb_src.wav")
        dst = TMP / "mb" / "mono_low.wav"
        code, d = run("monobass", src, "--out", dst)
        self.assertEqual(code, 0, d)
        self.assertLess(d["before"]["low_correlation"], 0.1)
        self.assertGreater(d["after"]["low_correlation"], 0.9)
        bp = "bandpass=f=1000:width_type=q:w=8,bandpass=f=1000:width_type=q:w=8"
        for ch in ("c0", "c1"):  # the 1 kHz part keeps its level in each channel
            self.assertAlmostEqual(mean_volume(dst, 1, 5, f"pan=mono|c0={ch}," + bp), mean_volume(src, 1, 5, f"pan=mono|c0={ch}," + bp), delta=0.3)
        anti = stereo("0.3*sin(2*PI*60*t)+0.2*sin(2*PI*1000*t)", "-0.3*sin(2*PI*60*t)+0.2*sin(2*PI*1000*t)", "mb_anti.wav")
        code, d = run("monobass", anti, "--out", TMP / "mb" / "anti.wav")
        self.assertLess(d["before"]["low_correlation"], -0.9)
        self.assertIsNone(d["after"]["low_correlation"])  # bass in anti-phase cancels in mono; only a faint residue is left

    def test_mix_shelves_and_automation(self):
        hi = lavfi(f"sine=frequency=8000:sample_rate={RATE}:duration=6", TMP / "audio" / "hi8k.wav", extra=("-ac", "2"))
        code, d = run("mix", hi, "--shelves", "-6", "--shelf-hz", "1500", "--out", TMP / "mix_shelf.wav", "--no-limit")
        self.assertEqual(code, 0, d)
        self.assertAlmostEqual(mean_volume(hi, 1, 5) - mean_volume(TMP / "mix_shelf.wav", 1, 5), 6.0, delta=0.5)
        dst = TMP / "mix_auto.wav"
        code, d = run("mix", FX["tone"], "--automate", "1:0=0,4=0,5=-6", "--out", dst, "--no-limit")
        self.assertEqual(code, 0, d)
        self.assertEqual(d["layers"][0]["automation"], [[0.0, 0.0], [4.0, 0.0], [5.0, -6.0]])
        self.assertAlmostEqual(mean_volume(dst, 1, 3) - mean_volume(dst, 6, 9), 6.0, delta=0.3)
        self.assertAlmostEqual(mean_volume(dst, 1, 3), mean_volume(FX["tone"], 1, 3), delta=0.2)
        code, d = run("mix", FX["tone"], "--automate", "2:0=0", "--out", TMP / "x.wav")
        self.assertIn("file number", d["error"])
        code, d = run("mix", FX["tone"], "--automate", "1:zero=0", "--out", TMP / "x.wav")
        self.assertIn("FILE:SECONDS=DB", d["error"])

    def test_mix_pan_keys_move_the_pan(self):
        # moving pan after arXiv:2610.34415 (AMBIT keyframed trajectories): linear between keys, equal power
        L, R = "pan=mono|c0=c0", "pan=mono|c0=c1"
        dst = TMP / "pk" / "sweep.wav"
        code, d = run("mix", FX["tone"], "--pan-keys", "1:1=-1,9=1", "--out", dst, "--no-limit")
        self.assertEqual(code, 0, d)
        self.assertEqual(d["layers"][0]["pan_keys"], [[1.0, -1.0], [9.0, 1.0]])
        diff = [mean_volume(dst, t, t + 1, L) - mean_volume(dst, t, t + 1, R) for t in range(1, 9)]
        self.assertTrue(all(a > b + 1 for a, b in zip(diff, diff[1:])), diff)  # steadily falling L/R
        self.assertLess(mean_volume(dst, 0.1, 0.9, R), -80)  # held hard left (the 16-bit floor) before the first key
        self.assertLess(mean_volume(dst, 9.1, 9.9, L), -80)  # and hard right after the last
        self.assertAlmostEqual(diff[3], -diff[4], delta=0.5)  # symmetric about the centre
        mid = TMP / "pk" / "centre.wav"
        code, d = run("mix", FX["tone"], "--pan-keys", "1:0=0,10=0", "--out", mid, "--no-limit")
        self.assertAlmostEqual(mean_volume(mid, 1, 9, L), mean_volume(mid, 1, 9, R), delta=0.5)
        self.assertAlmostEqual(mean_volume(mid, 1, 9, L), mean_volume(FX["tone"], 1, 9, L), delta=0.2)
        # fixed pan unchanged: --pans 0.5 sits cot(3pi/8) = -7.66 dB L/R, and one constant key renders the same file
        fixed, keyed = TMP / "pk" / "fixed.wav", TMP / "pk" / "keyed.wav"
        run("mix", FX["tone"], "--pans", "0.5", "--out", fixed, "--no-limit")
        run("mix", FX["tone"], "--pan-keys", "1:0=0.5", "--out", keyed, "--no-limit")
        self.assertAlmostEqual(mean_volume(fixed, 1, 9, L) - mean_volume(fixed, 1, 9, R), -7.66, delta=0.2)
        self.assertEqual(fixed.read_bytes(), keyed.read_bytes())
        code, d = run("mix", FX["tone"], "--pan-keys", "1:0=2", "--out", TMP / "x.wav")
        self.assertIn("--pan-keys", d["error"])
        code, d = run("mix", FX["tone"], "--pan-keys", "1:left=0", "--out", TMP / "x.wav")
        self.assertIn("FILE:SECONDS=PAN", d["error"])

    def test_master_peak_mode_and_lra_hint(self):
        code, d = run("master", FX["tone"], "--peak", "-6", "--out", TMP / "pre.wav")
        self.assertEqual(code, 0, d)
        self.assertEqual(d["mode"], "peak")
        self.assertAlmostEqual(d["after"]["sample_peak_db"], -6, delta=0.15)
        self.assertAlmostEqual(d["gain_db"], -6 - d["before"]["sample_peak_db"], delta=0.02)
        code, d = run("master", FX["tone"], "--peak", "3", "--out", TMP / "pre2.wav")
        self.assertIn("at or below 0", d["error"])
        code, d = run("master", FX["tone"], "--preset", "game-music", "--out", TMP / "gm.wav")
        self.assertTrue(d["lra_hint"])


ODE = """X:1
T:Steps and a motif
M:4/4
L:1/4
K:D
F F G A | A G F E | D D E F | F3/2 E/ E2 | F F G A | A G F E | D D E F | E3/2 D/ D2 |
"""
# a random walk: leaps everywhere, and a rhythm (in sixteenths) where no four durations in a row come back
WANDER = "\n".join(["X:1", "T:Random walk", "M:4/4", "L:1/16", "K:C", " ".join(
    p + str(d) for p, d in zip("C, a D g' E, c' F b G, d' A, e' B, f C g, a' D, b' E".split(),
                               (3, 1, 5, 2, 7, 1, 4, 6, 2, 3, 8, 1, 5, 3, 2, 6, 4, 1, 7, 2))) + " |]", ""])


class BarLengths(unittest.TestCase):
    def test_short_inner_bar_is_listed_and_roll_png_written(self):
        """render --check sums each bar (piropipo's point: one wrong length shifts every later note)."""
        src = TMP / "shortbar.abc"
        src.write_text("X:1\nT:Short bar\nM:4/4\nL:1/4\nQ:1/4=100\nK:C\nC D E F | G A B | c B A G | C4 |]\n", encoding="utf-8")
        png = TMP / "roll" / "shortbar.png"
        code, d = run("render", src, "--check", "--roll", png)
        self.assertEqual(code, 0, d)
        self.assertFalse(d["bar_lengths"]["ok"], d)
        self.assertEqual([(b["bar"], b["beats"]) for b in d["bar_lengths"]["bad"]], [(2, 3.0)])
        self.assertEqual(png.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertGreater(d["roll"]["width"], 100)
        code, d = run("render", FIXTURES / "tune.abc", "--check")
        self.assertTrue(d["bar_lengths"]["ok"], d["bar_lengths"])


class MelodyHints(unittest.TestCase):
    def test_wandering_line_gets_both_hints_and_a_motif_line_none(self):
        good, bad = TMP / "ode.abc", TMP / "wander.abc"
        good.write_text(ODE, encoding="utf-8")
        bad.write_text(WANDER, encoding="utf-8")
        code, d = run("render", good, "--check")
        self.assertEqual(code, 0, d)
        self.assertEqual(d["melody"][0]["hints"], [], d["melody"])
        self.assertGreater(d["melody"][0]["motif_share"], 0.65)
        code, d = run("render", bad, "--check")
        m = d["melody"][0]
        self.assertGreater(m["leap_share"], 0.25, m)
        self.assertLess(m["motif_share"], 0.65, m)
        self.assertEqual(len(m["hints"]), 2, m)

    def test_chords_and_short_lines_are_skipped(self):
        sc = mw.notation.Score()
        t = mw.notation.Track("pad")
        for i in range(16):  # block chords: three notes on every start, enough starts to pass the length check
            t.notes += [mw.notation.Note(i, 1, 60 + k) for k in (0, 4, 7)]
        sc.tracks.append(t)
        self.assertEqual(mw.notation.melody_hints(sc), [])
        t.notes = [mw.notation.Note(i, 1, 60 + i) for i in range(6)]
        self.assertEqual(mw.notation.melody_hints(sc), [])



FIXTURES = Path(__file__).resolve().parent / "fixtures"


def pitches(track):
    return [mw.notation.midi_name(n.pitch) for n in track.notes]


class NotationReaders(unittest.TestCase):
    """notation.py readers and writers: standard library only, no ffmpeg."""

    def test_abc_keys_lengths_repeats_and_chords(self):
        s, kind = mw.notation.load(FIXTURES / "tune.abc", chords=True)
        self.assertEqual(kind, "abc")
        self.assertEqual(s.title, "Fixture tune")
        self.assertEqual(s.tempos, [(0.0, 120.0)])
        self.assertAlmostEqual(s.length_beats(), 24.0)  # A B ending-1, A B ending-2
        mel = s.tracks[0]
        self.assertEqual(pitches(mel)[:4], ["G4", "B4", "D5", "B4"])  # C is middle C; d is an octave up
        self.assertEqual(pitches(mel)[7], "C#5")
        self.assertEqual(pitches(mel)[-2:], ["F#4", "G4"])  # K:G sharpens F
        starts = [round(n.start, 3) for n in mel.notes]
        self.assertEqual(starts[8:10], [8.0, 8.75])  # B>A: dotted then short
        self.assertEqual(starts[20:23], [20.0, 20.333, 20.667])  # (3ABA in one beat
        self.assertEqual(len(s.tracks), 2)  # --chords adds the chord part
        self.assertEqual(s.key, (1, "major"))
        self.assertEqual(s.warnings, [])

    def test_abc_bar_check_accidentals_and_voices(self):
        abc = "X:1\nT:t\nM:3/4\nL:1/4\nK:F\nB ^F F | B2 | F3 |\nV:2\nC, D, E, | F,3 | G,3 |\n"
        s = mw.notation.parse_abc(abc)
        top = pitches(s.tracks[0])
        self.assertEqual(top[:3], ["A#4", "F#4", "F#4"])  # B is flat in F (Bb = A#), ^F lasts to the bar line
        self.assertEqual(top[4], "F4")  # the bar line cancels ^F
        self.assertTrue(any("bar 2 lasts 2" in w for w in s.warnings), s.warnings)  # the 2-beat bar in 3/4
        self.assertEqual(pitches(s.tracks[1])[0], "C3")
        self.assertIn("no Q: tempo", " ".join(s.warnings))
        with self.assertRaises(mw.notation.NotationError):
            mw.notation.parse_abc("just some words")

    def test_mws_chords_stacks_slides_rests(self):
        text = ("title: Night road\nbpm: 90\nmeter: 4/4\n# a comment\n"
                "chords: Am7/G:4 F:2 G\nmelody: C4+E4:2 >G4:1 -:1\nmelody: A4:1/2 B4\npart bass 33: A2:4\n")
        f = Path(tempfile.mkdtemp(prefix="mw_mws_")) / "s.mws"
        f.write_text(text, encoding="utf-8")
        s, kind = mw.notation.load(f)
        self.assertEqual(kind, "mws")
        self.assertEqual(s.title, "Night road")
        self.assertEqual(s.tempos, [(0.0, 90.0)])
        mel = s.tracks[0]
        self.assertEqual(pitches(mel), ["C4", "E4", "G4", "A4", "B4"])
        self.assertEqual([n.start for n in mel.notes], [0.0, 0.0, 2.0, 4.0, 4.5])  # the rest moves A4 to beat 4
        self.assertEqual(mel.notes[4].dur, 0.5)  # B4 keeps the last length
        self.assertEqual(mel.notes[2].slide_in, -3)  # > slides up from E4
        self.assertEqual(s.tracks[1].program, 33)
        ch = s.tracks[-1]
        self.assertEqual(ch.name, "chords")  # chord lines play without --chords
        self.assertIn("G2", pitches(ch))  # slash bass under Am7
        self.assertAlmostEqual(max(n.end() for n in ch.notes), 10.0)  # 4 + 2 + one bar for bare G
        mid = f.with_suffix(".mid")
        mw.notation.write_midi(s, mid)
        self.assertEqual(len(mw.notation.parse_midi(mid.read_bytes()).notes()), len(s.notes()))
        wav = f.with_suffix(".wav")
        mw.notation.synth_wav(s, wav, rate=8000, tail=0.2)
        with wave.open(str(wav)) as w:
            self.assertGreater(w.getnframes(), 8000 * 6)
        for bad in ("melody: H4", "melody: C4:0", "chords: Xq7", "tempo: 3", "part: C4"):
            with self.assertRaises(mw.notation.NotationError, msg=bad):
                mw.notation.parse_mws(bad)

    def test_mws_presets_and_drum_steps(self):
        s = mw.notation.parse_mws("part kick: x...X...*2\npart shaker: xx:1/4 -:1 x\npart pad: A3+C4:4\npart lead 73: E5:1\n")
        kick, shaker, pad, lead = s.tracks
        self.assertTrue(kick.drums and shaker.drums and not pad.drums)
        self.assertEqual([n.start for n in kick.notes], [0.0, 2.0, 4.0, 6.0])
        self.assertEqual([n.vel for n in kick.notes[:2]], [100, 125])  # X accents
        self.assertEqual({n.pitch for n in kick.notes}, {36})
        self.assertEqual([n.start for n in shaker.notes], [0.0, 0.25, 1.5])  # a rest of 1, then the half-beat default
        self.assertEqual((pad.program, lead.program), (89, 73))  # preset program, or the one written
        with self.assertRaises(mw.notation.NotationError):
            mw.notation.parse_mws("part kick: C4:1")

    def test_arrange_writes_a_playable_mws(self):
        f = Path(tempfile.mkdtemp(prefix="mw_arr_")) / "a.mws"
        code, d = run("arrange", "--parts", "kick,brush,shaker,pad,bass,lead", "--chords", "Am F", "--bars", "4", "--out", f)
        self.assertEqual(code, 0, d)
        text = f.read_text(encoding="utf-8")
        self.assertIn("# chords: Am:4 F:4 Am:4 F:4", text)  # cycled; a comment since the pad holds them
        self.assertIn("part bass: A2:4 F2:4 A2:4 F2:4", text)
        self.assertEqual(d["beats"], 16.0)
        names = [t["name"] for t in d["tracks"]]
        self.assertEqual(names, ["kick", "brush", "shaker", "pad", "bass", "lead"])
        code, d = run("arrange", "--parts", "kick,hat", "--meter", "3/4", "--bars", "2", "--out", f)
        self.assertEqual(d["beats"], 6.0)
        self.assertIn("part hat: xxxxxx*2", f.read_text(encoding="utf-8"))
        code, d = run("arrange", "--parts", "kazoo", "--chords", "C", "--out", f)
        self.assertFalse(d["ok"])
        self.assertIn("no preset", d["error"])

    def test_tab_tuning_frets_and_step(self):
        s, kind = mw.notation.load(FIXTURES / "riff.txt", bpm=100)
        self.assertEqual(kind, "tab")
        self.assertEqual(s.tuning[-1], 38)  # the low string is labelled D: drop D
        ps = pitches(s.tracks[0])
        self.assertIn("C4", ps)  # D3 string, fret 10 (two digits)
        self.assertEqual(sorted(set(ps)), sorted({"D2", "D3", "G3", "A3", "F3", "C4"}))
        self.assertTrue(any("no rhythm" in w for w in s.warnings))
        s2, _ = mw.notation.load(FIXTURES / "riff.txt", tab_step=0.25)
        self.assertAlmostEqual(s2.tracks[0].notes[2].start - s2.tracks[0].notes[0].start, 4 * 0.25)
        with self.assertRaises(mw.notation.NotationError):
            mw.notation.parse_tuning("E2,A2", 6)

    def test_midi_round_trip(self):
        s, _ = mw.notation.load(FIXTURES / "tune.abc")
        f = Path(tempfile.mkdtemp(prefix="mw_nt_")) / "t.mid"
        mw.notation.write_midi(s, f)
        back = mw.notation.parse_midi(f.read_bytes())
        self.assertEqual(pitches(back.tracks[0]), pitches(s.tracks[0]))
        self.assertAlmostEqual(back.tempos[0][1], 120.0, places=3)
        self.assertEqual(back.meter, (4, 4))
        self.assertEqual(back.key, (1, "major"))
        for a, b in zip(s.tracks[0].notes, back.tracks[0].notes):
            self.assertAlmostEqual(a.start, b.start, places=2)
        shutil.rmtree(f.parent, ignore_errors=True)

    def test_musicxml_and_abc_writers_read_back(self):
        abc = "X:1\nT:w\nM:4/4\nL:1/8\nQ:1/4=90\nK:Bb\nB2 d2 f4 | e2 c2 B4- | B8 |]\n"
        s = mw.notation.parse_abc(abc)
        xml = mw.notation.write_musicxml(s)
        back = mw.notation.parse_musicxml(xml.encode())
        self.assertEqual(pitches(back.tracks[0]), pitches(s.tracks[0]))
        self.assertAlmostEqual(back.tracks[0].notes[-1].dur, 6.0)  # tied across the bar line
        self.assertEqual(back.tempos[0][1], 90.0)
        again = mw.notation.parse_abc(mw.notation.write_abc(s))
        self.assertEqual(pitches(again.tracks[0]), pitches(s.tracks[0]))
        self.assertEqual([n.start for n in again.tracks[0].notes], [n.start for n in s.tracks[0].notes])
        tab, warn = mw.notation.write_tab(s)
        self.assertIn("e|", tab)
        self.assertEqual(warn, [])

    def test_mono_slot_keeps_the_longer_note_and_key_estimate(self):
        sc = mw.notation.score_from_seconds([mw.notation.Note(0.0, 0.05, 62), mw.notation.Note(0.06, 0.6, 64)], 60)
        bars = mw.notation.quantised_stream(sc.tracks[0], 4, 16)
        self.assertEqual(bars[0][0][1], [64])
        notes = [mw.notation.Note(i, 1, p) for i, p in enumerate([57, 60, 64, 57, 62, 65, 57, 64, 69])]
        self.assertEqual(mw.notation.estimate_key(notes), (0, "minor"))  # A minor
        self.assertEqual(mw.notation.program_of("flute"), 73)
        with self.assertRaises(mw.notation.NotationError):
            mw.notation.program_of("kazoo")


class KeyFit(unittest.TestCase):
    """render --check key_fit: out-of-key notes on strong beats flag; passing notes and in-key tunes do not."""
    def fit(self, body, key="C"):
        return mw.notation.key_fit(mw.notation.parse_abc(f"X:1\nM:4/4\nL:1/8\nK:{key}\n{body}\n"))

    def test_in_key_and_passing_notes_pass(self):
        self.assertFalse(self.fit("C2 D2 E2 F2|G2 A2 B2 c2|")["flag"])
        d = self.fit("C2 D2 E2 F2|G2 A2 B2 c2|^c d c2 B2 A2|")  # short C# on a downbeat, stepwise c to d
        self.assertFalse(d["flag"], d)
        self.assertGreater(d["outside_share"], 0)

    def test_strong_beat_outside_flags(self):
        d = self.fit("C2 D2 E2 F2|^F4 G4|_B8|")
        self.assertTrue(d["flag"])
        self.assertTrue(d["declared"])
        self.assertEqual([f["bar"] for f in d["strong_beat_outside"]], [2, 3])
        self.assertGreater(d["outside_share"], 0.3)

    def test_minor_raised_seventh_is_in_key(self):
        self.assertFalse(self.fit("A2 B2 c2 d2|e4 ^G4|A8|", key="Am")["flag"])


class ChordHints(unittest.TestCase):
    """Voice-led chord track, render --check chord_fit and cadence (Surmani and Manus, Alfred's Essentials, Book 3)."""
    def abc(self, body, key="C", meter="4/4"):
        return mw.notation.parse_abc(f"X:1\nM:{meter}\nL:1/4\nQ:1/4=100\nK:{key}\n{body}\n")

    def motion(self, voiced):
        return sum(mw.notation.voice_motion(a, b) for a, b in zip(voiced, voiced[1:]))

    def test_voice_leading_moves_less_and_holds_shared_notes(self):
        N = mw.notation
        led, root = N.voice_lead("C F G C".split()), N.voice_lead("C F G C".split(), root_position=True)
        self.assertEqual(led[0], N.chord_pitches("C"))  # the first chord stays in root position
        self.assertEqual(root, [N.chord_pitches(c) for c in "C F G C".split()])
        self.assertEqual([[N.midi_name(p) for p in v] for v in led[1:3]], [["C3", "F3", "A3"], ["D3", "G3", "B3"]])
        self.assertEqual((self.motion(root), self.motion(led)), (60, 18))  # IV in second inversion, V in first
        for prog in ("C G Am F", "Am Dm E7 Am", "Dm7 G7 Cmaj7"):
            self.assertLess(self.motion(N.voice_lead(prog.split())), self.motion(N.voice_lead(prog.split(), True)) / 2, prog)
        slash = N.voice_lead(["Am", "Am/G", "F"])
        self.assertEqual(slash[1][0], 43)  # the named bass G2 stays under the voicing
        self.assertTrue(all(40 <= min(v) and max(v) <= 67 for v in N.voice_lead("A7 D7 E7 A7 Bb F#m C#dim".split())))
        self.assertIsNone(N.voice_lead(["Xq7"])[0])

    def test_chord_fit_flags_strong_beat_notes_outside_the_chord(self):
        clean = '"C"C C G G|"F"A A "C"G2|"F"F F "C"E E|"G"D D "C"C2|]'
        d = mw.notation.chord_fit(self.abc(clean))
        self.assertFalse(d["flag"], d)
        self.assertEqual(d["strong_beat_notes"], 8)
        d = mw.notation.chord_fit(self.abc('"C"C C G G|"F"B A "C"G2|"F"F F "C"E E|"G"D D "C"C2|]'))  # B on F's downbeat
        self.assertEqual([(f["bar"], f["note"], f["chord"]) for f in d["outside_chord"]], [(2, "B4", "F")])
        self.assertFalse(mw.notation.key_fit(self.abc('"F"B A "C"G2|]'))["flag"])  # in key, so key_fit misses it
        self.assertFalse(mw.notation.chord_fit(self.abc('"C"E E F G|"G"G F E D|]'))["flag"])  # passing quarters on beat 3
        self.assertTrue(mw.notation.chord_fit(self.abc('"G"E3/2 D/2 D2|]'))["flag"])  # a long note on the downbeat
        self.assertIsNone(mw.notation.chord_fit(self.abc("C D E F|]")))  # no chord symbols

    def test_cadence_names_the_ending(self):
        def end(chords, key="C"):
            body = "|".join(f'"{c}"C4' for c in chords.split()) + "|]"
            return mw.notation.cadence(self.abc(body, key))
        d = end("C F G7 C")
        self.assertEqual((d["roman"], d["ending"], d["declared"]), (["V7", "I"], "closed", True))
        self.assertEqual(end("C F C")["ending"], "other")  # plagal
        self.assertEqual(end("C Am F G")["roman"], ["IV", "V"])
        self.assertEqual(end("C Am F G")["ending"], "open")
        d = end("Am Dm E7 Am", key="Am")
        self.assertEqual((d["roman"], d["ending"]), (["V7", "i"], "closed"))
        self.assertEqual(end("Am F C Bdim", key="Am")["roman"], ["III", "iio"])
        self.assertIsNone(mw.notation.cadence(self.abc("C D E F|]")))


class ProcwrightInput(unittest.TestCase):
    """procwright (pcg.py) chords / melody / rhythm JSON read as scores."""

    def load(self, name):
        return mw.notation.load(FIXTURES / name)

    def test_chords_melody_rhythm_read(self):
        sc, kind = self.load("pcg_chords.json")
        self.assertEqual(kind, "procwright")
        self.assertEqual([t.name for t in sc.tracks], ["chords", "bass"])
        self.assertEqual(len(sc._labels), 8)
        self.assertEqual(sc._labels[-1][1], 4.0)  # the last chord held twice as long, as pcg.py renders it
        self.assertEqual(sc.tempos[0][1], 80.0)
        sc, _ = self.load("pcg_melody.json")
        self.assertEqual(sc.key, (0, "major"))
        self.assertEqual(sc.notes()[0].start, 0.0)
        self.assertEqual(sc.notes()[1].start, 0.5)  # step 2 of 16 = half a beat
        sc, _ = self.load("pcg_rhythm.json")
        self.assertTrue(any(t.drums for t in sc.tracks))
        self.assertEqual(sc.tempos[0][1], 110.0)

    def test_song_dict_and_clip_events(self):
        doc = {"chords": json.loads((FIXTURES / "pcg_chords.json").read_text()),
               "melody": json.loads((FIXTURES / "pcg_melody.json").read_text())}
        sc = mw.notation.parse_procwright(doc)
        sc.tempos = [(0.0, 120.0)]
        self.assertEqual(sc.length_beats(), 32.0)  # one bar a chord beside a melody
        ev = mw.notation.clip_events(sc)
        groups = {e["group"] for e in ev}
        self.assertEqual(groups, {"note", "bass", "chord"})
        ch = [e for e in ev if e["group"] == "chord"]
        self.assertEqual((ch[1]["t"], ch[1]["d"], ch[1]["label"]), (2.0, 2.0, "ii"))
        with self.assertRaises(mw.notation.NotationError):
            mw.notation.parse_procwright({"x": 1})

    def test_spread_flags_samey(self):
        a, _ = self.load("pcg_melody.json")
        b, _ = self.load("pcg_chords.json")
        self.assertTrue(mw.notation.spread([("a", a), ("a2", a)])["samey"])
        d = mw.notation.spread([("a", a), ("b", b)])
        self.assertFalse(d["samey"])
        self.assertEqual(d["distinct"], 2)


@NEEDS_FFMPEG
class NotationCommands(unittest.TestCase):
    def test_render_procwright_twice_and_mp4(self):
        dst, mp4 = TMP / "pw" / "mel.wav", TMP / "pw" / "mel.mp4"
        code, d = run("render", FIXTURES / "pcg_melody.json", "--synth", "builtin", "--twice", "--out", dst, "--mp4", mp4)
        self.assertEqual(code, 0, d)
        self.assertEqual(d["read_as"], "procwright")
        self.assertTrue(d["determinism"]["same_bytes"])
        self.assertTrue(mp4.exists() and mp4.stat().st_size > 10000)
        self.assertEqual(d["video"]["events"], 61 + 8)  # notes + chord labels
        code, d = run("spread", FIXTURES / "pcg_melody.json", FIXTURES / "pcg_melody.json")
        self.assertEqual(code, 0, d)
        self.assertTrue(d["samey"])

    def test_render_keeps_a_midi_file_it_did_not_write(self):
        d = TMP / "their_midi"
        d.mkdir()
        shutil.copy(FIXTURES / "tune.abc", d / "tune.abc")
        (d / "tune.mid").write_bytes(b"MThd their own arrangement")

        def render():
            code, r = run("render", d / "tune.abc", "--synth", "builtin", "--out", d / "tune.wav")
            self.assertEqual(code, 0, r)
            return Path(r["midi"]).name, [w for w in r["warnings"] if "so it stays" in w]
        for _ in range(2):  # the second run takes its own file of the first
            name, said = render()
            self.assertEqual((name, len(said)), ("tune_render.mid", 1))
        self.assertEqual((d / "tune.mid").read_bytes(), b"MThd their own arrangement")
        (d / "tune.mid").unlink()
        self.assertEqual([render(), render()], [("tune.mid", []), ("tune.mid", [])])
        self.assertEqual(sorted(p.name for p in d.glob("*.mid")), ["tune.mid", "tune_render.mid"])

    def test_rendering_a_midi_file_leaves_it_alone(self):
        # tune.mid to tune.wav wrote the tool's own MIDI over it: controllers and text were gone
        d = TMP / "own_midi"
        d.mkdir()
        run("notate", FIXTURES / "tune.abc", "--out", d / "tune.mid")
        raw = (d / "tune.mid").read_bytes() + b"MTrk" + (4).to_bytes(4, "big") + bytes([0, 0xFF, 0x2F, 0])  # a chunk no reader minds
        (d / "tune.mid").write_bytes(raw)
        code, r = run("render", d / "tune.mid", "--synth", "builtin", "--out", d / "tune.wav")
        self.assertEqual(code, 0, r)
        self.assertEqual((d / "tune.mid").read_bytes(), raw)
        self.assertEqual(Path(r["midi"]).name, "tune_render.mid")
        for args in (("render", d / "tune.mid", "--synth", "builtin", "--out", d / "x.wav", "--midi", d / "tune.mid"),
                     ("notate", d / "tune.mid", "--out", d / "tune.mid")):
            code, r = run(*args)
            self.assertEqual(code, 1, args)
            self.assertIn("is the input file itself", r["error"])
        self.assertEqual((d / "tune.mid").read_bytes(), raw)
        code, r = run("render", d / "tune.mid", "--check", "--roll", d / "tune.mid")
        self.assertIn("is the input file itself", r.get("error", ""))
        self.assertEqual((d / "tune.mid").read_bytes(), raw)

    def test_render_check_and_builtin_render(self):
        code, d = run("render", FIXTURES / "tune.abc", "--check")
        self.assertEqual(code, 0, d)
        self.assertEqual(d["read_as"], "abc")
        self.assertEqual(d["beats"], 24.0)
        self.assertIn("chord symbols were not played", " ".join(d["warnings"]))
        self.assertIn("key_fit", d)
        self.assertFalse(d["chord_fit"]["flag"], d["chord_fit"])
        self.assertEqual((d["cadence"]["roman"], d["cadence"]["ending"]), (["V", "I"], "closed"))
        code, d = run("render", FIXTURES / "tune.abc", "--check", "--chords", "--root-chords")
        self.assertEqual(code, 0, d)
        dst = TMP / "nt" / "tune.wav"
        code, d = run("render", FIXTURES / "tune.abc", "--chords", "--synth", "builtin", "--out", dst)
        self.assertEqual(code, 0, d)
        self.assertEqual(d["synth"], "builtin")
        self.assertTrue(Path(d["midi"]).exists())
        self.assertAlmostEqual(d["measure"]["duration_s"], 12.0 + 1.5, delta=0.1)  # 24 beats at 120 + the release tail
        self.assertGreater(mean_volume(dst, 0.5, 11), -40)

    def test_render_tab_slides_glide_on_one_pluck(self):
        """Tab / \\ and ~ become one sustained note with a pitch-bend glide, RPN 0 = +-12, on its own channel."""
        N = mw.notation
        sc = N.parse_tab((FIXTURES / "slide.txt").read_text(), bpm=90)
        slide = [t for t in sc.tracks if t.name == "tab slide"][0]
        self.assertEqual(len(slide.notes), 4)  # 7/9 and 9\\7 glide instead of re-plucking
        self.assertEqual(slide.notes[0].slide_in, -2)
        self.assertEqual(slide.notes[1].glide, [(0.25, 2)])
        self.assertEqual(slide.notes[3].glide, [(0.25, -2)])
        self.assertTrue(slide.notes[2].vib)
        curve = N.bend_curve(slide.notes[1], 60 / 90)
        self.assertGreater(max(v for _, v in curve), 2.0)  # overshoots the target
        self.assertAlmostEqual(curve[-1][1], 2.0, delta=0.35)  # and settles on it
        mid = TMP / "nt" / "slide.mid"
        mid.parent.mkdir(parents=True, exist_ok=True)
        N.write_midi(sc, mid)
        data = mid.read_bytes()
        ch = 1  # the slide track follows the plain tab track
        self.assertIn(bytes([0xB0 | ch, 101, 0, 0, 0xB0 | ch, 100, 0]), data)
        self.assertIn(bytes([0xB0 | ch, 6, 12]), data)
        self.assertGreater(data.count(bytes([0xE0 | ch])), 50)  # a bend curve, not a single jump
        self.assertEqual(data.count(bytes([0x90 | ch])), 4)  # four plucks, not six
        dst = TMP / "nt" / "slide.wav"
        code, d = run("render", FIXTURES / "slide.txt", "--bpm", "90", "--synth", "builtin", "--slide-engine", "string",
                      "--out", dst)
        self.assertEqual(code, 0, d)
        self.assertEqual(d["slides"], {"notes": 4, "bend_range": 12, "engine": "string"})
        self.assertGreater(mean_volume(dst, 0.0, 2.0), -45)

    def test_render_tab_transposed_flac_and_errors(self):
        dst = TMP / "nt" / "riff.flac"
        code, d = run("render", FIXTURES / "riff.txt", "--bpm", "90", "--transpose", "-2", "--synth", "builtin", "--out", dst)
        self.assertEqual(code, 0, d)
        self.assertEqual(d["tracks"][0]["range"][0], "C2")  # D2 down a tone
        self.assertEqual(mw.probe(dst)["codec"], "flac")
        code, d = run("render", FIXTURES / "tune.abc", "--synth", "fluidsynth", "--out", TMP / "nt" / "x.wav")
        if not mw.fluidsynth_bin():
            self.assertFalse(d["ok"])
            self.assertIn("FluidSynth not found", d["error"])
        code, d = run("render", FIXTURES / "tune.abc")
        self.assertIn("--out", d["error"])
        code, d = run("render", FIXTURES / "tune.abc", "--program", "kazoo", "--check")
        self.assertIn("unknown instrument", d["error"])

    def test_notate_formats(self):
        for to, ext, marker in (("abc", ".abc", "K:G"), ("musicxml", ".musicxml", "<score-partwise"), ("tab", ".txt", "e|")):
            dst = TMP / "nt" / ("tune" + ext)
            code, d = run("notate", FIXTURES / "tune.abc", "--out", dst)
            self.assertEqual(code, 0, d)
            self.assertEqual(d["to"], to)
            self.assertIn(marker, Path(dst).read_text(encoding="utf-8"))
        mid = TMP / "nt" / "tune.mid"
        code, d = run("notate", FIXTURES / "tune.abc", "--out", mid)
        self.assertEqual(d["to"], "midi")
        code, d = run("notate", mid, "--bpm", "60", "--out", TMP / "nt" / "slow.abc")
        self.assertEqual(code, 0, d)
        self.assertAlmostEqual(d["beats"], 12.0)  # MIDI keeps its timing: 12 s at 60 bpm is 12 beats
        self.assertIn("snapped to a grid", " ".join(d["warnings"]))
        code, d = run("notate", FIXTURES / "tune.abc", "--out", TMP / "nt" / "x.pdf")
        self.assertFalse(d["ok"])

    def test_transcribe(self):
        a = TMP / "audio"
        seq = lavfi(f"aevalsrc='0.4*sin(2*PI*if(lt(t,0.5),440,if(lt(t,1),493.88,if(lt(t,1.5),523.25,0)))*t)*lt(t,1.5)':s={RATE}:d=2.5",
                    a / "abc_seq.wav")
        try:
            import librosa  # noqa: F401
            have = True
        except ImportError:
            have = False
        code, d = run("transcribe", seq, "--out", TMP / "nt" / "seq.mid", "--to", "abc,musicxml,tab", "--bpm", "120",
                      "--lowest", "C4", "--highest", "C6")
        if not have:
            if REQUIRE_LIBROSA:
                self.fail("MUSICWRIGHT_REQUIRE_LIBROSA=1 but librosa is not installed")
            self.assertFalse(d["ok"])
            self.assertIn("uv run", d["fix"])
            self.assertIn("transcribe", d["fix"])
            return
        self.assertEqual(code, 0, d)
        names = d["tracks"][0]
        self.assertEqual(names["range"], ["A4", "C5"])
        self.assertTrue(all(Path(f).exists() for f in d["files"].values()))
        back = mw.notation.parse_midi(Path(d["files"]["midi"]).read_bytes())
        self.assertEqual([mw.notation.midi_name(n.pitch) for n in back.notes()], ["A4", "B4", "C5"])
        self.assertLess(d["duration_s"], 1.7)  # nothing in the silent tail
        code, d = run("transcribe", seq, "--out", TMP / "nt" / "seq.abc")
        self.assertIn(".mid", d["error"])


@NEEDS_FFMPEG
class OutFolders(unittest.TestCase):
    def test_commands_create_missing_out_folders(self):
        base = TMP / "deep"
        cases = [
            ("master", FX["tone"], "--out", base / "m" / "x.wav"),
            ("edit", FX["tone"], "--end", "2", "--out", base / "e" / "x.wav"),
            ("join", FX["tone330"], FX["tone550"], "--xfade", "1", "--out", base / "j" / "x.wav"),
            ("loop", FX["tone"], "--bars", "2", "--bpm", "120", "--out", base / "l" / "x.wav"),
            ("duck", FX["bed"], "--under", FX["key"], "--out", base / "d" / "x.wav"),
            ("sheet", FX["tone"], "--out", base / "s" / "x.png"),
        ]
        for argv in cases:
            with self.subTest(cmd=argv[0]):
                code, d = run(*argv)
                self.assertEqual(code, 0, d)
                self.assertTrue(Path(argv[-1]).is_file())


class FakeHost:
    """A localhost stand-in for ComfyUI and the ACE-Step REST server, serving one WAV for every take."""

    def __init__(self, wav_bytes):
        import http.server
        import threading
        host = self
        self.wav = wav_bytes
        self.prompts, self.tasks, self.fail, self.pending, self.lost = [], [], False, set(), set()
        self.break_seeds, self.refuse = set(), set()  # REST takes that fail, and that the server turns down
        self.nodes = {"AudioLatentRepaintMask", "AceStepSFTGenerate"}
        comfy = [r["params"] for r in mw.recipes().values() if r["route"] == "comfy"]
        unets = sorted({p["unet"] for p in comfy if "unet" in p})
        checkpoints = sorted({p["checkpoint"] for p in comfy if "checkpoint" in p})

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send(self, obj=None, raw=None, ctype="application/json"):
                body = raw if raw is not None else json.dumps(obj).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                p = self.path
                if p == "/system_stats":
                    self.send({"system": {"comfyui_version": "test"}, "devices": [{"name": "fake gpu", "vram_total": 16 * 2 ** 30}]})
                elif p == "/models/diffusion_models":
                    self.send(unets + ["some_image_model.safetensors"])
                elif p == "/models/checkpoints":
                    self.send(checkpoints)
                elif p == "/queue":
                    self.send({"queue_running": [], "queue_pending": [["x"]] + [[1, pid] for pid in host.pending]})
                elif p.startswith("/history/"):
                    pid = p.rsplit("/", 1)[1]
                    if pid in host.pending or pid in host.lost:
                        self.send({})
                        return
                    bad = host.fail is True or pid in (host.fail or ())
                    st = {"status_str": "error", "completed": False, "messages": [["execution_error", {
                        "node_type": "KSampler", "exception_message": "Allocation on device"}]]} if bad else {"status_str": "success", "completed": True}
                    self.send({pid: {"status": st, "outputs": {"10": {"audio": [{"filename": f"{pid}_00001_.wav", "subfolder": "musicwright", "type": "output"}]}}}})
                elif p.startswith("/view") or p.startswith("/v1/audio"):
                    self.send(raw=host.wav, ctype="audio/wav")
                elif p.startswith("/object_info/"):
                    name = p.rsplit("/", 1)[1]
                    self.send({name: {"input": {}}} if name in host.nodes else {})
                elif p == "/health":
                    self.send({"data": {"status": "ok"}})
                else:
                    self.send_error(404)

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                ctype = self.headers.get("Content-Type", "")
                if ctype.startswith("multipart/form-data"):
                    import email
                    msg = email.message_from_bytes(b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + raw)
                    body, host.uploads = {}, {}
                    for part in msg.get_payload():
                        name = part.get_param("name", header="content-disposition")
                        if part.get_filename():
                            host.uploads[name] = part.get_payload(decode=True)
                        else:
                            body[name] = part.get_payload(decode=True).decode("utf-8")
                    body = json.loads(body.get("param_obj", "{}"))
                else:
                    body = json.loads(raw or b"{}")
                if self.path == "/prompt":
                    host.prompts.append(body)
                    self.send({"prompt_id": f"p{len(host.prompts)}", "number": len(host.prompts), "node_errors": {}})
                elif self.path == "/upload/image":
                    self.send({"name": "src.wav", "subfolder": "musicwright", "type": "input"})
                elif self.path == "/release_task":
                    host.tasks.append(body)
                    if body["seed"] in host.refuse:
                        self.send_error(500)
                        return
                    self.send({"data": {"task_id": f"t{len(host.tasks)}"}})
                elif self.path == "/query_result" and host.tasks[int(body["task_id_list"][0][1:]) - 1]["seed"] in host.break_seeds:
                    self.send({"data": [{"task_id": body["task_id_list"][0], "status": 2, "result": "out of memory"}]})
                elif self.path == "/query_result":
                    res = json.dumps([{"file": "/v1/audio?path=take.wav", "metas": {"bpm": 90}}])
                    self.send({"data": [{"task_id": body["task_id_list"][0], "status": 1, "result": res}]})
                else:
                    self.send_error(404)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = "http://127.0.0.1:%d" % self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


@NEEDS_FFMPEG
class GenAgainstFakeHost(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake = FakeHost(Path(FX["tone"]).read_bytes())

    @classmethod
    def tearDownClass(cls):
        cls.fake.close()

    def test_doctor_sees_the_host_and_its_models(self):
        old = os.environ["MUSICWRIGHT_ACESTEP"]
        os.environ["MUSICWRIGHT_ACESTEP"] = self.fake.url
        try:
            code, d = run("doctor", "--host", self.fake.url)
        finally:
            os.environ["MUSICWRIGHT_ACESTEP"] = old
        h = d["comfyui"][0]
        self.assertTrue(h["up"])
        self.assertEqual((h["device"], h["vram_gb"], h["queue"]), ("fake gpu", 16.0, {"running": 0, "pending": 1}))
        self.assertNotIn("some_image_model.safetensors", h["music_models"])
        self.assertTrue(d["acestep_rest"]["up"])
        self.assertEqual(sorted(d["recipes_runnable"]), sorted(mw.recipes()))

    def test_comfy_gen_downloads_measures_and_logs(self):
        d = TMP / "proj_gen"
        run("new", d, "--name", "gen", "--use", "game-loop")
        n0 = len(self.fake.prompts)
        code, r = run("gen", "--caption", "bright flute", "--seeds", "7,8", "--duration", "30", "--name", "flute",
                      "--host", "http://127.0.0.1:%d,%s" % (unused_port(), self.fake.url), "--out", d / "takes")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["host"], self.fake.url)  # the unreachable host is skipped
        self.assertEqual(len(self.fake.prompts) - n0, 2)
        self.assertEqual([Path(t["file"]).name for t in r["takes"]], ["flute_s7.wav", "flute_s8.wav"])
        self.assertAlmostEqual(r["takes"][0]["measure"]["duration_s"], 10.0, delta=0.01)
        self.assertEqual(Path(r["ledger"]).resolve(), (d / "ledger.jsonl").resolve())
        rows = mw.read_jsonl(d / "ledger.jsonl")
        self.assertEqual([(x["take"], x["seed"], x["recipe"]) for x in rows], [("flute_s7", 7, "acestep-xl-sft"), ("flute_s8", 8, "acestep-xl-sft")])
        self.assertEqual(rows[0]["params"]["cfg"], mw.recipes()["acestep-xl-sft"]["params"]["cfg"])
        code, r2 = run("gen", "--caption", "bright flute", "--seeds", "7", "--name", "flute", "--host", self.fake.url, "--out", d / "takes")
        self.assertEqual(Path(r2["takes"][0]["file"]).name, "flute_s7_2.wav")  # never overwrites a take
        code, v = run("verdict", d / "takes" / "flute_s8.wav", "keep")
        self.assertTrue(v["matched_take"])

    def test_comfy_repaint_uploads_and_checks_the_node(self):
        n0 = len(self.fake.prompts)
        code, r = run("gen", "--task", "repaint", "--src", FX["tone"], "--start", "2", "--end", "4", "--caption", "x",
                      "--seeds", "5", "--host", self.fake.url, "--out", TMP / "gen_repaint")
        self.assertEqual(code, 0, r)
        self.assertEqual(self.fake.uploads["image"], Path(FX["tone"]).read_bytes())
        g = self.fake.prompts[n0]["prompt"]
        self.assertEqual(g["11"]["inputs"]["audio"], "musicwright/src.wav")
        row = mw.read_jsonl(Path(r["ledger"]))[-1]
        self.assertEqual((row["task"], row["recipe"]), ("repaint", "acestep-xl-sft"))
        self.fake.nodes = set()
        try:
            code, r = run("gen", "--task", "repaint", "--src", FX["tone"], "--start", "2", "--caption", "x",
                          "--seeds", "5", "--host", self.fake.url, "--out", TMP / "gen_repaint")
        finally:
            self.fake.nodes = {"AudioLatentRepaintMask", "AceStepSFTGenerate"}
        self.assertEqual(code, 1, r)
        self.assertIn("custom_nodes", r["error"])

    def test_yue2_cover_licence_reaches_the_ledger(self):
        for wait in ((), ("--no-wait",)):
            d = TMP / ("gen_cover" + "".join(wait))
            code, r = run("gen", "--recipe", "yue2-3b-int8", "--task", "cover", "--src", FX["tone"], "--caption", "folk",
                          "--lyrics", "[Verse] la", "--seeds", "6", "--host", self.fake.url, "--out", d, *wait)
            self.assertEqual(code, 0, r)
            if wait:
                code, r = run("gen", "--collect", d)
                self.assertEqual(code, 0, r)
            row = mw.read_jsonl(d / "ledger.jsonl")[-1]
            self.assertEqual(row["type"], "take")
            self.assertIn("SheetSage2", row["model"])
        code, r = run("gen", "--recipe", "yue2-3b-int8", "--caption", "folk", "--lyrics", "[Verse] la", "--seeds", "6",
                      "--host", self.fake.url, "--out", TMP / "gen_song")
        self.assertNotIn("SheetSage2", mw.read_jsonl(Path(r["ledger"]))[-1]["model"])

    def test_no_wait_queues(self):
        code, r = run("gen", "--caption", "x", "--seeds", "3", "--host", self.fake.url, "--out", TMP / "gen_nowait", "--no-wait")
        self.assertEqual(code, 0, r)
        self.assertTrue(r["queued"])
        self.assertTrue(r["jobs"][0]["prompt_id"].startswith("p"))
        self.assertIn("--collect", r["next"])

    def test_no_wait_then_collect(self):
        d = TMP / "proj_collect"
        run("new", d, "--name", "collect", "--use", "game-loop")
        code, r = run("gen", "--caption", "slow harp", "--seeds", "4,5", "--name", "harp", "--host", self.fake.url,
                      "--out", d / "takes", "--no-wait")
        self.assertEqual(code, 0, r)
        p4, p5 = [j["prompt_id"] for j in r["jobs"]]
        self.assertEqual([x["type"] for x in mw.read_jsonl(d / "ledger.jsonl")], ["queued", "queued"])
        self.fake.pending.add(p5)
        try:
            code, c = run("gen", "--collect", d / "takes")
        finally:
            self.fake.pending.discard(p5)
        self.assertEqual(code, 0, c)
        self.assertEqual([Path(t["file"]).name for t in c["takes"]], ["harp_s4.wav"])
        self.assertEqual([x["prompt_id"] for x in c["pending"]], [p5])
        code, c2 = run("gen", "--collect", d)
        self.assertEqual([Path(t["file"]).name for t in c2["takes"]], ["harp_s5.wav"])
        self.assertEqual(c2["pending"], [])
        code, c3 = run("gen", "--collect", d)  # nothing left; never downloads a take twice
        self.assertEqual(c3["takes"], [])
        takes = [x for x in mw.read_jsonl(d / "ledger.jsonl") if x["type"] == "take"]
        self.assertEqual([(x["take"], x["recipe"], x["caption"], x["prompt_id"]) for x in takes],
                         [("harp_s4", "acestep-xl-sft", "slow harp", p4), ("harp_s5", "acestep-xl-sft", "slow harp", p5)])
        self.assertAlmostEqual(takes[0]["measure"]["duration_s"], 10.0, delta=0.01)

    def test_collect_logs_a_failed_job_once(self):
        d = TMP / "proj_collect_fail"
        run("gen", "--caption", "x", "--seeds", "6", "--host", self.fake.url, "--out", d, "--no-wait")
        self.fake.fail = True
        try:
            code, c = run("gen", "--collect", d)
            code2, c2 = run("gen", "--collect", d)
        finally:
            self.fake.fail = False
        self.assertEqual((code, len(c["failed"]), c2["failed"]), (0, 1, []))

    def test_collect_says_that_a_job_is_lost(self):
        d = TMP / "proj_collect_lost"
        code, r = run("gen", "--caption", "x", "--seeds", "6", "--host", self.fake.url, "--out", d, "--no-wait")
        self.fake.lost.add(r["jobs"][0]["prompt_id"])
        code, c = run("gen", "--collect", d)
        self.assertEqual((code, c["pending"], c["takes"]), (0, [], []))
        self.assertIn("no longer has this job", c["failed"][0]["error"])
        self.assertEqual(run("gen", "--collect", d)[1]["failed"], [])  # said once

    def test_no_wait_is_comfy_only(self):
        code, r = run("gen", "--recipe", "acestep-rest", "--caption", "x", "--seeds", "1", "--out", TMP / "gen_rest_nw", "--no-wait")
        self.assertEqual(code, 1)
        self.assertIn("--no-wait is for ComfyUI", r["error"])

    def test_failed_job_fails_soft(self):
        self.fake.fail = True
        try:
            code, r = run("gen", "--caption", "x", "--seeds", "3", "--host", self.fake.url, "--out", TMP / "gen_fail")
        finally:
            self.fake.fail = False
        self.assertEqual(code, 1)
        self.assertIn("seed 3: ComfyUI stopped job", r["error"])
        self.assertIn("KSampler: Allocation on device", r["error"])

    def test_a_failed_seed_does_not_lose_the_others(self):
        n = len(self.fake.prompts)
        self.fake.fail = {f"p{n + 2}"}
        try:
            code, r = run("gen", "--caption", "x", "--seeds", "1,2,3", "--name", "mixed", "--host", self.fake.url, "--out", TMP / "gen_mixed")
        finally:
            self.fake.fail = False
        self.assertEqual(code, 0, r)
        self.assertEqual([Path(t["file"]).name for t in r["takes"]], ["mixed_s1.wav", "mixed_s3.wav"])
        self.assertEqual([(f["seed"], "Allocation on device" in f["error"]) for f in r["failed"]], [(2, True)])

    def test_model_missing_on_host(self):
        from unittest import mock
        rs = json.loads(json.dumps(mw.recipes()))
        rs["acestep-xl-sft"]["params"]["unet"] = "absent_model.safetensors"
        with mock.patch.object(mw, "recipes", return_value=rs):
            code, r = run("gen", "--caption", "x", "--seeds", "3", "--host", self.fake.url, "--out", TMP / "gen_fail")
        self.assertEqual(code, 1)
        self.assertIn("no absent_model.safetensors", r["error"])

    def test_rest_gen(self):
        old = os.environ["MUSICWRIGHT_ACESTEP"]
        os.environ["MUSICWRIGHT_ACESTEP"] = self.fake.url
        try:
            code, r = run("gen", "--recipe", "acestep-rest", "--caption", "quick draft", "--seeds", "9", "--bpm", "100",
                          "--name", "draft", "--out", TMP / "gen_rest")
        finally:
            os.environ["MUSICWRIGHT_ACESTEP"] = old
        self.assertEqual(code, 0, r)
        self.assertEqual(Path(r["takes"][0]["file"]).name, "draft_s9.wav")
        self.assertEqual(r["takes"][0]["metas"], {"bpm": 90})
        sent = self.fake.tasks[-1]
        self.assertEqual((sent["prompt"], sent["seed"], sent["bpm"]), ("quick draft", 9, 100))
        rows = mw.read_jsonl(TMP / "gen_rest" / "ledger.jsonl")
        self.assertEqual(rows[-1]["route"], "rest")

    def test_a_failed_rest_take_does_not_lose_the_others(self):
        from unittest import mock
        real, out = mw.http, TMP / "gen_rest_mixed"
        with mock.patch.dict(os.environ, {"MUSICWRIGHT_ACESTEP": self.fake.url}), mock.patch.object(mw.time, "sleep"):
            def go(*more):
                return run("gen", "--recipe", "acestep-rest", "--caption", "x", "--name", "m", "--out", out, *more)
            self.fake.break_seeds, self.fake.refuse = {2}, {4}
            try:
                code, r = go("--seeds", "1,2,3,4,5")
                self.assertEqual(code, 0, r)
                self.assertEqual([Path(t["file"]).name for t in r["takes"]], ["m_s1.wav", "m_s3.wav", "m_s5.wav"])
                self.assertEqual([(f["seed"], f["error"][:30]) for f in r["failed"]], [(2, "ACE-Step task failed: {\"task_i"), (4, "the ACE-Step server refused th")])
                self.assertEqual([w["seed"] for w in mw.read_jsonl(out / "ledger.jsonl")], [1, 3, 5])
                code, r = go("--seeds", "2")
                self.assertEqual(code, 1)
                self.assertIn("seed 2: ACE-Step task failed", r["error"])
            finally:
                self.fake.break_seeds, self.fake.refuse = set(), set()
            # the server goes away with the second take: the first is kept, nothing waits for the third

            def http(url, payload=None, timeout=30):
                if url.endswith("/release_task") and payload["seed"] == 7:
                    raise mw.urllib.error.URLError("connection refused")
                return real(url, payload, timeout)
            with mock.patch.object(mw, "http", http):
                code, r = go("--seeds", "6,7,8")
            self.assertEqual(code, 0, r)
            self.assertEqual([t["seed"] for t in r["takes"]], [6])
            self.assertEqual([(f["seed"], f["error"][:9]) for f in r["failed"]], [(7, "the ACE-S"), (8, "not sent:")])

    def test_rest_repaint_reports_the_level_outside_the_window(self):
        # the server's whole-file peak normalisation, imitated: source outside 4-6 s scaled by -3 dB, a louder window
        rate, tmpd = 48000, TMP / "repaint_fx"
        tmpd.mkdir(exist_ok=True)
        x = mw.decode_f32(FX["tone"], rate, tmpd)
        g = 10 ** (-3 / 20)
        y = [v * g for v in x]
        for i in range(2 * 4 * rate, 2 * 6 * rate):
            y[i] = x[i] * 4 * g
        normalised = tmpd / "normalised.wav"
        mw.encode_f32(y, rate, normalised, tmpd)
        old, old_wav = os.environ["MUSICWRIGHT_ACESTEP"], self.fake.wav
        os.environ["MUSICWRIGHT_ACESTEP"] = self.fake.url
        try:
            self.fake.wav = normalised.read_bytes()
            code, r = run("gen", "--recipe", "acestep-rest", "--task", "repaint", "--src", FX["tone"], "--start", "4", "--end", "6",
                          "--caption", "x", "--seeds", "3", "--name", "rp", "--out", TMP / "gen_rest_repaint")
            self.fake.wav = Path(FX["tone"]).read_bytes()  # a server that left the rest alone
            code2, r2 = run("gen", "--recipe", "acestep-rest", "--task", "repaint", "--src", FX["tone"], "--start", "4", "--end", "6",
                            "--caption", "x", "--seeds", "4", "--name", "rp", "--out", TMP / "gen_rest_repaint")
        finally:
            os.environ["MUSICWRIGHT_ACESTEP"], self.fake.wav = old, old_wav
        self.assertEqual((code, code2), (0, 0), (r, r2))
        self.assertAlmostEqual(r["takes"][0]["outside_gain_db"], -3.0, delta=0.05)
        self.assertTrue(any("-3.00 dB from the source" in w for w in r["warnings"]), r)
        self.assertAlmostEqual(r2["takes"][0]["outside_gain_db"], 0.0, delta=0.01)
        self.assertFalse(any("repaint window" in w for w in r2.get("warnings", [])), r2)
        self.assertIsNone(mw.outside_gain_db(FX["tone"], FX["tone"], 0, None, margin=0))  # nothing outside the window

    def test_rest_takes_are_never_overwritten(self):
        # a second run with the same name and seed replaced the first take, verdict and all; ComfyUI takes were already safe
        old, old_wav = os.environ["MUSICWRIGHT_ACESTEP"], self.fake.wav
        os.environ["MUSICWRIGHT_ACESTEP"] = self.fake.url
        names = []
        try:
            for wav in (FX["tone"], FX["tone220"]):
                self.fake.wav = Path(wav).read_bytes()
                code, r = run("gen", "--recipe", "acestep-rest", "--caption", "x", "--seeds", "9", "--name", "again", "--out", TMP / "gen_rest_twice")
                self.assertEqual(code, 0, r)
                names.append(Path(r["takes"][0]["file"]))
        finally:
            os.environ["MUSICWRIGHT_ACESTEP"], self.fake.wav = old, old_wav
        self.assertEqual([p.stem for p in names], ["again_s9", "again_s9_2"])
        self.assertEqual([p.read_bytes() for p in names], [Path(FX[k]).read_bytes() for k in ("tone", "tone220")])

    def test_rest_lego_uploads_the_source(self):
        old = os.environ["MUSICWRIGHT_ACESTEP"]
        os.environ["MUSICWRIGHT_ACESTEP"] = self.fake.url
        try:
            code, r = run("gen", "--recipe", "acestep-rest", "--task", "lego", "--src", FX["tone220"], "--track", "woodwinds",
                          "--caption", "second flute", "--seeds", "5", "--model", "acestep-v15-base", "--name", "layer",
                          "--out", TMP / "gen_lego")
        finally:
            os.environ["MUSICWRIGHT_ACESTEP"] = old
        self.assertEqual(code, 0, r)
        self.assertEqual(self.fake.uploads["src_audio"], Path(FX["tone220"]).read_bytes())
        sent = self.fake.tasks[-1]
        self.assertEqual((sent["task_type"], sent["track_name"], sent["model"], sent["thinking"], sent["audio_duration"]),
                         ("lego", "woodwinds", "acestep-v15-base", False, 12.0))
        row = mw.read_jsonl(TMP / "gen_lego" / "ledger.jsonl")[-1]
        self.assertEqual((row["task"], row["track"], Path(row["src"]).name), ("lego", "woodwinds", "tone220.wav"))


@NEEDS_FFMPEG
class Analyze(unittest.TestCase):
    def test_analyze(self):
        try:
            import librosa  # noqa: F401
            have = True
        except ImportError:
            have = False
        code, d = run("analyze", FX["clicks"])
        if not have:
            if REQUIRE_LIBROSA:
                self.fail("MUSICWRIGHT_REQUIRE_LIBROSA=1 but librosa is not installed")
            self.assertEqual(code, 1)  # a soft failure the agent acts on: one JSON object, exit 1 (references/cli.md)
            self.assertFalse(d["ok"])
            self.assertIn("librosa", d["error"])
            self.assertIn("uv run", d["fix"])
            self.assertIn("--with librosa", d["fix"])
            self.assertIn("clicks.wav", d["fix"])
            self.assertIn("analyze", d["fix"])
            return
        self.assertEqual(code, 0, d)
        self.assertTrue(d["ok"])
        bpm = d["files"][0]["tempo_bpm"]
        self.assertTrue(any(abs(bpm - t) / t < 0.05 for t in (60, 120, 240)), bpm)
        self.assertIn(d["files"][0]["key"].split()[1], ("major", "minor"))
        self.assertIn("tuning", d["files"][0])
        self.assertIn("share", d["files"][0]["repetition"])


def have_librosa():
    try:
        import librosa  # noqa: F401
        return True
    except ImportError:
        if REQUIRE_LIBROSA:
            raise
        return False


@NEEDS_FFMPEG
@unittest.skipUnless(have_librosa(), "librosa not installed (analyze's soft failure is tested above)")
class AnalyzeMusic(unittest.TestCase):
    """Tuning, repetition and sections on synthetic tones with a known answer (books track 11)."""

    @classmethod
    def setUpClass(cls):
        a = str(TMP / "audio")
        sharp = 440 * 2 ** (30 / 1200)  # 30 cents above A440
        cls.sharp = lavfi(f"sine=frequency={sharp:.3f}:sample_rate=22050:duration=20", f"{a}/sharp.wav")
        cls.mild = lavfi(f"sine=frequency={440 * 2 ** (20 / 1200):.3f}:sample_rate=22050:duration=20", f"{a}/mild.wav")
        cls.wide = lavfi(f"sine=frequency={440 * 2 ** (42 / 1200):.3f}:sample_rate=22050:duration=20", f"{a}/wide.wav")
        cls.drift = lavfi(f"aevalsrc='0.3*sin(2*PI*if(lt(t,50),440,{sharp:.3f})*t)':s=22050:d=100", f"{a}/drift.wav")
        cls.steady = lavfi("aevalsrc='0.3*sin(2*PI*440*t)':s=22050:d=100", f"{a}/steady.wav")
        arp = "0.3*sin(2*PI*220*pow(2,{}/12)*t)"
        # a four-note figure that repeats every 4 s for four minutes, and three minutes that never repeat
        cls.loop = lavfi("aevalsrc='" + arp.format("mod(floor(t),4)*3") + "':s=22050:d=240", f"{a}/loop.wav")
        cls.through = lavfi("aevalsrc='" + arp.format("floor(12*mod(abs(sin(floor(t)*12.9898)*43758.5453),1))") + "':s=22050:d=180",
                            f"{a}/through.wav")
        # A (an arpeggio) 0-15 s, B (a held two-note chord) 15-40 s, A again 40-60 s, over a click every 0.6 s
        cls.aba = lavfi("aevalsrc='if(lt(t,15)+gte(t,40)," + arp.format("mod(floor(t*2),3)*4")
                        + ",0.2*sin(2*PI*370*t)+0.2*sin(2*PI*554*t))+if(lt(mod(t,0.6),0.01),0.6*sin(2*PI*2000*t),0)'"
                        ":s=22050:d=60", f"{a}/aba.wav")

    def codes(self, row):
        return [f["code"] for f in row["flags"]]

    def test_harmony_rate(self):
        a = str(TMP / "audio")
        def triad(f):
            return "+".join(f"0.15*sin(2*PI*{f}*pow(2,{n}/12)*t)" for n in (0, 4, 7))
        moving = lavfi("aevalsrc='if(lt(mod(t,8),2)," + triad(261.63) + ",if(lt(mod(t,8),4)," + triad(349.23)
                       + ",if(lt(mod(t,8),6)," + triad(392.0) + "," + triad(220.0) + ")))':s=22050:d=40", f"{a}/moving.wav")
        drone = lavfi("aevalsrc='" + triad(261.63) + "':s=22050:d=40", f"{a}/drone.wav")
        code, d = run("analyze", moving, drone)
        self.assertEqual(code, 0, d)
        m, g = d["files"]
        self.assertAlmostEqual(m["harmony"]["changes_per_min"], 30, delta=6)
        self.assertLess(m["harmony"]["longest_span_s"], 4)
        self.assertEqual(g["harmony"]["changes_per_min"], 0)
        self.assertEqual(g["harmony"]["top2_share"], 1)
        self.assertEqual(g["flags"], [])

    def test_offset_and_gap(self):
        code, d = run("analyze", FX["tone"], self.sharp)
        self.assertEqual(code, 0, d)
        plain, sharp = d["files"]
        self.assertLess(abs(plain["tuning"]["cents"]), 5)
        self.assertAlmostEqual(sharp["tuning"]["cents"], 30, delta=5)
        self.assertNotIn("OFF-A440", self.codes(plain))
        self.assertIn("OFF-A440", self.codes(sharp))
        self.assertAlmostEqual(sharp["cents_from_first"], 30, delta=5)

    def test_gap_flag_over_30_cents(self):
        code, d = run("analyze", FX["tone"], self.mild, self.wide)
        self.assertEqual(code, 0, d)
        _, mild, wide = d["files"]
        self.assertAlmostEqual(mild["cents_from_first"], 20, delta=5)
        self.assertNotIn("TUNING-GAP", self.codes(mild))
        self.assertAlmostEqual(wide["cents_from_first"], 42, delta=5)
        self.assertIn("TUNING-GAP", self.codes(wide))

    def test_drift(self):
        code, d = run("analyze", self.drift, self.steady)
        self.assertEqual(code, 0, d)
        moving, steady = d["files"]
        self.assertAlmostEqual(moving["tuning"]["trend_cents"], 30, delta=6)
        self.assertIn("DRIFT", self.codes(moving))
        self.assertLess(abs(steady["tuning"]["trend_cents"]), 3)
        self.assertNotIn("DRIFT", self.codes(steady))

    def test_repeats(self):
        code, d = run("analyze", self.loop, self.through)
        self.assertEqual(code, 0, d)
        loop, through = d["files"]
        self.assertGreaterEqual(loop["repetition"]["share"], 0.9)
        self.assertNotIn("REPEATS", self.codes(loop))  # reported, not flagged (listening check 2026-10-23)
        self.assertLess(through["repetition"]["share"], 0.5)
        self.assertNotIn("REPEATS", self.codes(through))

    def test_sections(self):
        for arg in ("3", "A|B|A return", None):
            code, d = run("analyze", self.aba, "--sections", *([arg] if arg else []))
            self.assertEqual(code, 0, d)
            secs = d["files"][0]["sections"]
            self.assertEqual(len(secs), 3, (arg, secs))
            self.assertAlmostEqual(secs[1]["start_s"], 15, delta=3)
            self.assertAlmostEqual(secs[2]["start_s"], 40, delta=3)
            self.assertAlmostEqual(secs[-1]["end_s"], 60, delta=0.5)
            self.assertEqual(secs[0]["start_bar"], 1)
            for s in secs[1:]:  # boundaries move to the nearest beat (the clicks)
                self.assertLess(abs(s["start_s"] - round(s["start_s"] / 0.6) * 0.6), 0.07, s)
        self.assertEqual([s["name"] for s in secs], [None, None, None])
        code, d = run("analyze", self.aba, "--sections", "A|B|A return")
        self.assertEqual(d["files"][0]["sections"][2]["name"], "A return")
        code, d = run("analyze", self.aba)
        self.assertNotIn("sections", d["files"][0])


def run_ok(*argv):
    return run(*argv)[1]


class OwnerPicks20261106(unittest.TestCase):
    def _tone(self, name, expr, dur=6):
        out = TMP / name
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={dur}", str(out)], check=True)
        return out

    @NEEDS_FFMPEG
    def test_seam_chords_tell_same_notes_from_different(self):
        same = self._tone("c_same.wav", "0.3*sin(2*PI*440*t)")
        other = self._tone("c_other.wav", "if(lt(t,3),0.3*sin(2*PI*440*t),0.3*sin(2*PI*311.13*t))")
        a = run_ok("seam", str(same), str(other), "--chords")["files"]
        self.assertGreater(a[0]["chords"]["similarity"], 0.95)
        self.assertLess(a[1]["chords"]["similarity"], 0.5)
        self.assertEqual(a[0]["chords"]["head_pitches"][0], "A")

    @NEEDS_FFMPEG
    def test_diff_identical_after_gain_and_finds_an_added_tone(self):
        a = self._tone("d_a.wav", "0.3*sin(2*PI*440*t)")
        quiet = self._tone("d_q.wav", "0.15*sin(2*PI*440*t)")
        add = self._tone("d_add.wav", "0.3*sin(2*PI*440*t)+0.1*sin(2*PI*1000*t)")
        low = run_ok("diff", str(a), str(quiet), "--out", str(TMP / "d1.wav"))
        self.assertTrue(low["residual_db"] is None or low["residual_db"] < -40)
        self.assertAlmostEqual(low["gain_applied_db"], 6.0, delta=0.2)
        hi = run_ok("diff", str(a), str(add), "--out", str(TMP / "d2.wav"))
        self.assertGreater(hi["residual_db"], -20)
        raw = run_ok("diff", str(a), str(quiet), "--out", str(TMP / "d3.wav"), "--raw")
        self.assertAlmostEqual(raw["residual_db"], -6.0, delta=0.3)

    @NEEDS_FFMPEG
    def test_loop_bits(self):
        src = self._tone("l_src.wav", "0.3*sin(2*PI*440*t)", 8)
        for bits, codec in ((16, "pcm_s16le"), (24, "pcm_s24le")):
            out = TMP / f"l{bits}.wav"
            d = run_ok("loop", str(src), "--out", str(out), "--bits", str(bits), "--xfade", "0.5")
            self.assertTrue(d["ok"])
            self.assertEqual(mw.probe(out)["codec"], codec)
            self.assertEqual(d["seam"]["verdict"], "clean")

    @NEEDS_FFMPEG
    def test_analyze_bpm_and_key_ends(self):
        try:
            import librosa  # noqa: F401
        except ImportError:
            self.skipTest("librosa not installed")
        src = self._tone("k.wav", "0.3*sin(2*PI*440*t)", 12)
        d = run_ok("analyze", str(src), "--bpm", "90")["files"][0]
        self.assertEqual(d["tempo_prior_bpm"], 90)
        self.assertIn("head", d["key_ends"])


@NEEDS_FFMPEG
class Envelopes(unittest.TestCase):
    def env(self, path, *extra):
        dst = TMP / (Path(path).stem + "_env.json")
        code, d = run("envelopes", path, "--fps", "30", "--json", dst, *extra)
        self.assertEqual(code, 0, d)
        return d, json.loads(dst.read_text(encoding="utf-8"))

    def test_sine_sweep_lights_bands_in_order(self):
        src = lavfi(f"aevalsrc='0.5*sin(2*PI*40*(exp(t*5.2983/6)-1)*6/5.2983)':s={RATE}:d=6", TMP / "audio" / "sweep.wav")
        _, d = self.env(src)
        self.assertEqual(d["frames"], 180)
        self.assertEqual(len(d["energy"][0]), len(d["bands"]))
        self.assertTrue(any(b["frame_ms"] > 100 for b in d["bands"]), d["bands"][:3])  # the sub-bass long frame
        dom = [max(range(len(r)), key=lambda i: d["energy_db"][f][i]) for f, r in enumerate(d["energy"])][3:-3]
        self.assertEqual(dom, sorted(dom), dom)
        self.assertGreaterEqual(dom[-1] - dom[0], 12)

    def test_silence_is_flat(self):
        src = lavfi(f"anullsrc=r={RATE}:cl=mono:d=2", TMP / "audio" / "silence.wav")
        _, d = self.env(src)
        self.assertEqual(d["frames"], 60)
        self.assertTrue(all(v == 0.0 for r in d["energy"] for v in r))
        self.assertEqual(d["onsets"], [])
        self.assertEqual(d["beats"], [])
        self.assertTrue(all(v == 0.0 for v in d["loudness"]))

    def test_click_track_beats_within_one_frame(self):
        s, d = self.env(FX["clicks"], "--bands", "8")
        self.assertEqual(len(d["bands"]), 8)
        self.assertAlmostEqual(d["tempo_bpm"], 120, delta=2)
        self.assertGreaterEqual(len(d["beats"]), 20, d["beats"])
        for b in d["beats"]:
            self.assertLessEqual(abs(b - round(b * 2) / 2), 1 / 30 + 1e-6, d["beats"])
        self.assertEqual(len(d["chroma"][0]), 12)

    def test_mp3_is_refused_unless_allowed(self):
        mp3 = TMP / "audio" / "tone_env.mp3"
        ff("-i", FX["tone"], "-t", "2", "-c:a", "libmp3lame", mp3)
        code, d = run("envelopes", mp3, "--fps", "10")
        self.assertEqual(code, 1)
        self.assertIn("MP3", d["error"])
        code, d = run("envelopes", mp3, "--fps", "10", "--allow-mp3")
        self.assertEqual(code, 0, d)
        self.assertTrue(d["warnings"])


@NEEDS_FFMPEG
class StemCheck(unittest.TestCase):
    """mw.py stemcheck on synthetic stems: three gated parts that never play in step, their exact sum as the mix,
    then the same stems with an invented tone, with 30% of one part leaked into another, and at half level."""

    @classmethod
    def setUpClass(cls):
        d = TMP / "stems"
        d.mkdir(exist_ok=True)
        cls.d = d

        def gen(src, name, af):
            ff("-f", "lavfi", "-i", src, "-af", af, "-c:a", "pcm_f32le", d / name)

        def mix(names, out, pre=""):
            ins = []
            for n in names:
                ins += ["-i", d / n]
            ff(*ins, "-filter_complex", pre + f"amix=inputs={len(names)}:normalize=0", "-c:a", "pcm_f32le", d / out)

        gen(f"sine=f=220:r={RATE}:d=4", "low.wav", "volume='if(lt(mod(t,2),1),0.5,0)':eval=frame")
        gen(f"anoisesrc=c=pink:r={RATE}:a=0.2:d=4:seed=3", "noise.wav", "volume='if(lt(mod(t,1.5),0.75),1,0)':eval=frame")
        gen(f"sine=f=3000:r={RATE}:d=4", "high.wav", "volume='if(lt(mod(t,0.7),0.35),0.3,0)':eval=frame")
        mix(["low.wav", "noise.wav", "high.wav"], "mix.wav")
        gen(f"sine=f=1000:r={RATE}:d=4", "tone.wav", "volume=0.3")
        mix(["noise.wav", "tone.wav"], "noise_tone.wav")
        ff("-i", d / "low.wav", "-af", "volume=0.7", "-c:a", "pcm_f32le", d / "low70.wav")
        ff("-i", d / "noise.wav", "-i", d / "low.wav", "-filter_complex", "[1]volume=0.3[b];[0][b]amix=inputs=2:normalize=0",
           "-c:a", "pcm_f32le", d / "noise_bleed.wav")
        for n in ("low", "noise", "high"):
            ff("-i", d / f"{n}.wav", "-af", "volume=0.5", "-c:a", "pcm_f32le", d / f"{n}_half.wav")

    def check(self, *stems, extra=()):
        code, r = run("stemcheck", self.d / "mix.wav", *[self.d / s for s in stems], *extra)
        self.assertTrue(r["ok"], r)
        return code, r

    def test_clean_stems_rebuild_the_mix(self):
        _, r = self.check("low.wav", "noise.wav", "high.wav")
        self.assertLess(r["residual_db"], -60)
        self.assertTrue(r["pass"], r["flags"])
        self.assertTrue(all(b["residual_db"] < -60 for b in r["bands"]), r["bands"])
        self.assertAlmostEqual(sum(s["share_pct"] for s in r["stems_detail"]), 100, delta=15)
        self.assertTrue(all(p["corr"] < 0.3 for p in r["bleed"]), r["bleed"])

    def test_invented_tone_is_flagged_in_its_band(self):
        _, r = self.check("low.wav", "noise_tone.wav", "high.wav")
        self.assertGreater(r["residual_db"], -15)
        self.assertFalse(r["pass"])
        self.assertTrue(any("do not sum" in f for f in r["flags"]), r["flags"])
        bands = {b["band"]: b for b in r["bands"]}
        self.assertTrue(bands["mid"]["flag"], bands)  # the 1 kHz tone sits in the mid band
        self.assertFalse(bands["low"]["flag"], bands)

    def test_missing_stem_is_flagged(self):
        _, r = self.check("low.wav", "noise.wav")
        self.assertGreater(r["residual_db"], -15)
        self.assertEqual(r["stems"], 2)

    def test_bleed_raises_the_pair_correlation(self):
        _, clean = self.check("low.wav", "noise.wav", "high.wav")
        _, leak = self.check("low70.wav", "noise_bleed.wav", "high.wav")
        self.assertLess(leak["residual_db"], -60)  # bleed moves content between stems; the sum still holds
        c0, c1 = clean["bleed"][0]["corr"], leak["bleed"][0]["corr"]
        self.assertGreater(c1, c0 + 0.3, (c0, c1))
        self.assertFalse(leak["bleed"][0]["flag"])  # 30% bleed scores about 0.4, under the default 0.6
        _, strict = self.check("low70.wav", "noise_bleed.wav", "high.wav", extra=("--bleed", "0.3"))
        self.assertTrue(strict["bleed"][0]["flag"], strict["bleed"])
        self.assertTrue(any("bleed" in f for f in strict["flags"]))

    def test_scaled_stems_are_named_as_a_level_change(self):
        _, r = self.check("low_half.wav", "noise_half.wav", "high_half.wav")
        self.assertGreater(r["residual_db"], -15)
        self.assertAlmostEqual(r["best_gain"], 2.0, delta=0.02)
        self.assertLess(r["gain_fitted_residual_db"], -60)
        self.assertTrue(any("scaled" in f for f in r["flags"]), r["flags"])

    def test_near_silent_stem_and_json_out(self):
        quiet = self.d / "quiet.wav"
        ff("-i", self.d / "high.wav", "-af", "volume=0.001", "-c:a", "pcm_f32le", quiet)
        out = self.d / "report.json"
        _, r = self.check("low.wav", "noise.wav", "quiet.wav", extra=("--json", out))
        self.assertTrue(r["stems_detail"][2]["silent"])
        self.assertTrue(all(not p["flag"] for p in r["bleed"] if "quiet.wav" in (p["a"], p["b"])))
        self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["stems"], 3)

    def test_missing_file_fails_soft(self):
        code, r = run("stemcheck", self.d / "mix.wav", self.d / "nope.wav")
        self.assertEqual(code, 1)
        self.assertFalse(r["ok"])

class Fatigue(unittest.TestCase):
    def test_no_rest_one_track(self):
        code, d = run("fatigue", "230")
        self.assertEqual(code, 0, d)
        self.assertEqual(d["plays_per_hour"], 15.7)
        self.assertEqual(d["music_fraction"], 1.0)

    def test_rest_between_songs(self):
        code, d = run("fatigue", "230", "--gap", "120,300", "--seed", "7")
        self.assertEqual(code, 0, d)
        self.assertTrue(8.0 <= d["plays_per_hour"] <= 9.0, d)
        self.assertTrue(0.50 <= d["music_fraction"] <= 0.60, d)

    def test_per_track_repeats(self):
        code, d = run("fatigue", "200", "100", "--session", "600")
        self.assertEqual(d["plays_per_track"], [2.0, 2.0])

    def test_bad_input_fails_soft(self):
        code, d = run("fatigue", "0")
        self.assertEqual(code, 1)
        self.assertFalse(d["ok"])

class LyricChecks(unittest.TestCase):
    def test_tag_conflicts(self):
        w = mw.tag_conflicts("solo violin, warm female vocal", "[Intro]\n[Guitar Solo]\n[Verse - male vocal]\nla la")
        self.assertTrue(any("guitar" in x for x in w), w)
        self.assertTrue(any("male voice" in x for x in w), w)
        self.assertEqual(mw.tag_conflicts("acoustic guitar folk, male vocal", "[Guitar Solo]\n[Verse - male]"), [])
        self.assertTrue(mw.tag_conflicts("instrumental piano", "[Chorus - female vocal]"))

    def test_gen_dry_run_warns(self):
        code, d = run("gen", "--recipe", "acestep-xl-sft", "--caption", "solo violin", "--lyrics", "[Guitar Solo]",
                      "--seeds", "1", "--out", TMP / "lint_out", "--dry-run")
        self.assertEqual(code, 0, d)
        self.assertTrue(any("guitar" in x for x in d.get("warnings", [])), d)

    def test_lyric_rate(self):
        import promptlint
        verse = "[Verse]\n" + "\n".join(["walking home beneath the city light"] * 20)  # 9 syllables a line
        codes = lambda d: [c for c, _ in promptlint.lint("", verse, duration=d)]
        self.assertIn("lyric-rate", codes(40))      # 180 syllables in 40 s: 4.5 a second
        self.assertNotIn("lyric-rate", codes(120))  # 1.5 a second
        self.assertNotIn("lyric-rate", codes(None))
        self.assertEqual(promptlint.sung_syllables("[Chorus]\n\u6771\u4eac\u306e\u591c"), 4)  # one per kana or kanji
        self.assertNotIn("lyric-rate", [c for c, _ in promptlint.lint("", "[instrumental]", duration=10)])

    def test_promptlint_flash(self):
        """--model flash: ACE Music v1 Flash's prompt format (harvest item ace-music-v1-flash,
        https://github.com/ACE-Music/ACE-Music-V1-Flash at 1ee1691). Its own examples stack arrangement notes in a
        tag, carry a tempo in the description and write vocalizations out, which the ACE-Step checks warn about."""
        import promptlint
        flash = lambda *a, **k: [c for c, _ in promptlint.lint(*a, model="flash", **k)]
        cap = "Retrowave, punchy drums, expressive female vocal, 118 BPM"
        lyr = ("[Intro - Driving Piano, Clean Drums]\nHey hey hey\n\n[Verse 1 - Soft Lead, Tight Bass]\n"
               "Aaaaah, walking home tonight\n(oh yeah)\n\n[Chorus - Full Band, Stacked Harmonies]\n"
               "Stay a little longer\n\n[Guitar Solo - Electric Guitar, Punch Drums]\n\n[Final Chorus - Full Band]\n"
               "Stay a little longer\n\n[Outro - Piano Fades Out]")
        self.assertEqual(flash(cap, lyr, duration=180), [])
        self.assertTrue({"tag-stack", "caption-meta", "stretched-vowel"} <= {c for c, _ in promptlint.lint(cap, lyr)})
        # length: the service refuses past 4096; within 20 of it the model's prompt loses the end of the lyrics
        pad = lambda n: "[Verse]\n" + "a" * (n - len(cap) - 8)
        self.assertEqual(flash(cap, pad(4076)), [])
        over = promptlint.lint(cap, pad(4084), model="flash")  # the size of upstream's own example 020
        self.assertEqual([c for c, _ in over], ["flash-length"])
        self.assertIn("last 8 characters", over[0][1])
        refused = promptlint.lint(cap, pad(4100), model="flash")
        self.assertEqual([c for c, _ in refused], ["flash-length"])
        self.assertIn("cut 4", refused[0][1])
        self.assertEqual(flash("", "[Verse]\nla la"), ["flash-caption"])
        self.assertEqual(flash(cap, lyr, duration=601), ["flash-duration"])
        self.assertEqual(flash(cap, lyr, duration=600), [])
        # layout: a chorus written once, lines before any tag, numbering, a voice with no words
        once = promptlint.lint(cap, "[Verse 1]\nwalking home\n[Chorus]\nstay with me\n[Verse 2]\nstill here\n[Chorus]\n[Outro]", model="flash")
        self.assertEqual([c for c, _ in once], ["flash-chorus-once"])
        self.assertIn("line 7", once[0][1])
        self.assertEqual(flash(cap, "[Pre-Chorus]\n[Chorus]\nstay with me\n[Post-Chorus]"), [])  # only chorus tags count
        self.assertEqual(flash("lo-fi hip hop beat, instrumental", "[Intro - Rhodes]\n\n[Hook]\n\n[Chorus]\n\n[Chorus]"), [])
        self.assertEqual(flash(cap, "walking home\n[Chorus]\nstay with me"), ["flash-no-section"])
        self.assertEqual(flash(cap, "[Verse]\n1. walking home\n2) still here\n\u2728 stay"), ["flash-not-sung"] * 3)
        self.assertEqual(flash(cap, "[Verse]\n24 hours from home"), [])  # a number that is sung
        self.assertEqual(flash(cap, "[Intro]\n[Guitar Solo]"), ["flash-no-words"])
        self.assertEqual(flash(cap, ""), [])  # no lyrics at all: an instrumental by choice
        # the default mode is unchanged, and the command line takes the switch
        self.assertNotIn("flash-length", [c for c, _ in promptlint.lint(cap, pad(5000))])
        lf = TMP / "flash_lyrics.txt"
        lf.write_text("[Verse]\nwalking home\n[Chorus]\nstay with me\n[Chorus]\n", encoding="utf-8")
        script = os.path.join(ROOT, "skills", "musicwright", "scripts", "promptlint.py")
        p = subprocess.run([sys.executable, script, "--model", "flash", "--caption", cap, "--lyrics-file", str(lf), "--json"],
                           capture_output=True, text=True)
        self.assertEqual([w["code"] for w in json.loads(p.stdout)], ["flash-chorus-once"], p.stderr)

    def test_gen_dry_run_warns_lyric_rate(self):
        lyr = "\n".join(["walking home beneath the city light"] * 20)
        code, d = run("gen", "--recipe", "acestep-xl-sft", "--caption", "warm piano pop", "--lyrics", lyr,
                      "--duration", "40", "--seeds", "1", "--out", TMP / "rate_out", "--dry-run")
        self.assertEqual(code, 0, d)
        self.assertTrue(any("a second" in x for x in d.get("warnings", [])), d)
        code, d = run("gen", "--recipe", "acestep-xl-sft", "--caption", "warm piano pop", "--lyrics", lyr,
                      "--duration", "120", "--seeds", "1", "--out", TMP / "rate_out", "--dry-run")
        self.assertFalse(any("a second" in x for x in d.get("warnings", [])), d)

    def test_score_logic(self):
        lyrics = "[Verse]\nthe river runs to the sea\nI wait by the open door\n[Chorus]\nhold on hold on"
        r = mw.lyric_score(lyrics, "the river runs to sea. hold on, hold on")
        self.assertEqual(r["ref_words"], 16)
        self.assertEqual(r["missed_lines"], ["I wait by the open door"])
        self.assertAlmostEqual(r["wer"], round(7 / 16, 3), places=3)
        self.assertEqual(mw.lyric_score("a b", "a b")["wer"], 0.0)

    def test_lyriccheck_with_transcript(self):
        lf, tf = TMP / "lyr.txt", TMP / "heard.txt"
        lf.write_text("[Verse]\nhello there world", encoding="utf-8")
        tf.write_text("hello world", encoding="utf-8")
        code, d = run("lyriccheck", "take.wav", "--lyrics-file", lf, "--transcript", tf)
        self.assertEqual(code, 0, d)
        self.assertAlmostEqual(d["takes"][0]["wer"], 0.333, places=3)

    def test_the_recogniser_gets_samples_not_a_path(self):
        """PyAV 19 broke faster-whisper's own file reader, so the snippet decodes with ffmpeg."""
        fake = TMP / "fakefw"
        fake.mkdir(exist_ok=True)
        (fake / "numpy.py").write_text("float32 = 'f4'\ndef frombuffer(b, t): return b\n", encoding="utf-8")
        (fake / "faster_whisper.py").write_text(
            "class S: text = 'ok'\nclass WhisperModel:\n def __init__(self, *a, device=None, **k): self.d = device\n"
            " def transcribe(self, x, **k):\n  assert not k.get('vad_filter')\n  assert isinstance(x, bytes) and len(x) == 4 * 8000, len(x)\n"
            "  if self.d != 'cpu': raise RuntimeError('Library cublas64_12.dll is not found or cannot be loaded')\n  return [S()], None\n", encoding="utf-8")
        wav = TMP / "half.wav"
        subprocess.run([mw.ffmpeg_bin(), "-v", "error", "-y", "-f", "lavfi", "-i", "sine=440:d=0.5:r=16000", str(wav)], check=True)
        p = subprocess.run([sys.executable, "-c", mw.WHISPER_SNIPPET, str(wav), "base", mw.ffmpeg_bin()], capture_output=True,
                           text=True, env=dict(os.environ, PYTHONPATH=str(fake)))
        self.assertEqual((p.returncode, p.stdout), (0, "ok"), p.stderr)

    def test_lyriccheck_missing_take_fails_soft(self):
        lf = TMP / "lyr2.txt"
        lf.write_text("one two", encoding="utf-8")
        code, d = run("lyriccheck", TMP / "nope.wav", "--lyrics-file", lf)
        self.assertEqual(code, 1)
        self.assertFalse(d["ok"])


def drum_beat(path, bpm, bars, pattern, jitter_ms=0.0, seed=3, rate=44100):
    """A drum loop written sample by sample: pitch-dropping sine kick, noise snare with a body, differentiated-noise
    hat, each hit at its 16-step position plus an offset in ms (and a seeded jitter). The bar starts at 0.25 s."""
    rng = mw.random.Random(seed)
    step = 60.0 / bpm / 4
    x = [0.0] * int((bars * 16 * step + 1.0) * rate)
    for b in range(bars):
        for inst, hits in pattern.items():
            for st, off in hits:
                i0 = int(round((0.25 + (b * 16 + st) * step + (off + rng.uniform(-jitter_ms, jitter_ms)) / 1000) * rate))
                if inst == "kick":
                    ph = 0.0
                    for i in range(int(0.25 * rate)):
                        t = i / rate
                        ph += 2 * mw.math.pi * (50 + 90 * mw.math.exp(-t * 30)) / rate
                        x[i0 + i] += 0.8 * mw.math.sin(ph) * mw.math.exp(-t * 12)
                elif inst == "snare":
                    for i in range(int(0.18 * rate)):
                        t = i / rate
                        x[i0 + i] += (0.5 * rng.uniform(-1, 1) * mw.math.exp(-t * 25)
                                      + 0.3 * mw.math.sin(2 * mw.math.pi * 190 * t) * mw.math.exp(-t * 30))
                else:
                    w = [0.0] + [rng.uniform(-1, 1) for _ in range(int(0.05 * rate))]
                    for i in range(len(w) - 1):
                        x[i0 + i] += 0.3 * (w[i + 1] - w[i]) * mw.math.exp(-i / rate * 90)
    peak = max(abs(v) for v in x)
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", ""))
        w.writeframes(b"".join(int(29000 * v / peak).to_bytes(2, "little", signed=True) for v in x))
    return str(path)


def step_row(band, step):
    return next(r for r in band["steps"] if r["step"] == step)


@NEEDS_FFMPEG
class Groove(unittest.TestCase):
    """groove: offsets of kick, snare and hat hits from a grid fitted to the kick, per step of the bar."""

    def test_early_snare_against_the_kick(self):
        hats = [(k, 0) for k in range(0, 16, 2)]
        f = drum_beat(TMP / "audio" / "early_snare.wav", 90, 4,
                      {"kick": [(0, 0), (8, 0)], "snare": [(4, -18), (12, -18)], "hat": hats})
        code, d = run("groove", f, "--bpm", 90)
        self.assertEqual(code, 0, d)
        self.assertEqual(d["anchor"], "low")
        self.assertAlmostEqual(d["bpm_fitted"], 90, delta=0.05)
        low, mid, high = d["bands"]["low"], d["bands"]["mid"], d["bands"]["high"]
        for st in (1, 9):  # the kicks are the grid
            self.assertAlmostEqual(step_row(low, st)["median_ms"], 0, delta=0.5)
        for st in (5, 13):  # snare 18 ms early, read in the mid band
            self.assertAlmostEqual(step_row(mid, st)["median_ms"], -18, delta=1.0)
            self.assertLess(step_row(low, st)["level_db"], -6)  # its body leaks into low, well under the kick
        for st in (3, 7, 11, 15):  # hats alone on the off-beat eighths, on time
            self.assertAlmostEqual(step_row(high, st)["median_ms"], 0, delta=1.0)
        self.assertAlmostEqual(high["swing_pct"]["eighth"], 50, delta=1.0)
        self.assertGreater(d["band_delay_ms"]["low"], 0.3)  # the low-pass delay was measured and taken off

    def test_late_kick_swung_sixteenths_and_a_tempo_slightly_off(self):
        hats = [(k, 25 if k % 2 else 0) for k in range(16)]
        f = drum_beat(TMP / "audio" / "late_kick.wav", 88.4, 6,
                      {"kick": [(0, 12), (7, 12), (10, 12)], "snare": [(4, -9), (12, -9)], "hat": hats}, jitter_ms=2)
        code, d = run("groove", f, "--bpm", 88)
        self.assertEqual(code, 0, d)
        self.assertAlmostEqual(d["bpm_fitted"], 88.4, delta=0.1)
        self.assertEqual([r["step"] for r in d["bands"]["low"]["steps"] if r["level_db"] > -6], [1, 8, 11])
        # against the kick, 12 ms late: snare 21 ms early, hats 12 ms early on the beat and 13 ms late off it
        mid, high = d["bands"]["mid"], d["bands"]["high"]
        self.assertAlmostEqual(step_row(mid, 5)["median_ms"], -21, delta=1.5)
        self.assertAlmostEqual(step_row(high, 3)["median_ms"], -12, delta=1.5)
        self.assertAlmostEqual(step_row(high, 4)["median_ms"], 13, delta=1.5)
        self.assertAlmostEqual(high["swing_pct"]["sixteenth"], 57.4, delta=1.0)  # 50 * (1 + 25 / 169.7)
        # the same beat read against the snare: the kick is 21 ms late
        code, d = run("groove", f, "--bpm", 88, "--anchor", "mid")
        self.assertEqual(code, 0, d)
        self.assertAlmostEqual(step_row(d["bands"]["low"], 1)["median_ms"], 21, delta=1.5)

    def test_triplet_grid_and_options(self):
        f = drum_beat(TMP / "audio" / "triplets.wav", 100, 3,
                      {"kick": [(0, 0), (8, 0)], "hat": [(k, 0) for k in range(16)]})
        code, d = run("groove", f, "--bpm", 100, "--steps", 12, "--beats", 4)
        self.assertEqual(code, 0, d)
        self.assertEqual(d["step_ms"], 200.0)
        self.assertGreater(d["bands"]["high"]["off_grid"], 0)  # sixteenths fall between triplet steps
        code, d = run("groove", f, "--bpm", 100, "--steps", 10, "--beats", 4)
        self.assertIn("multiple", d["error"])
        self.assertEqual(run("groove", f, "--bpm", 100, "--anchor", "all")[0], 1)
        code, d = run("groove", f, "--bpm", 100, "--no-bands")
        self.assertEqual(code, 0, d)
        self.assertEqual(list(d["bands"]), ["all"])
        self.assertEqual(d["band_delay_ms"], {})

    def test_silence_fails_soft(self):
        quiet = lavfi(f"anullsrc=r={RATE}:cl=mono", TMP / "audio" / "groove_quiet.wav", extra=("-t", "2"))
        code, d = run("groove", quiet, "--bpm", 90)
        self.assertEqual(code, 1, d)
        self.assertFalse(d["ok"])
        self.assertIn("--bpm", d["error"])


class GrooveMaths(unittest.TestCase):
    def test_swing_and_grid_fit(self):
        import groove
        step = 0.125  # 120 bpm sixteenths
        self.assertEqual(groove.swing_pct({0: [0, 0], 1: [step * 1000 / 3] * 2}, step, 1), 66.7)  # triplet swing
        self.assertEqual(groove.swing_pct({0: [5, 5], 2: [5, 5]}, step, 2), 50.0)
        self.assertIsNone(groove.swing_pct({0: [0]}, step, 1))
        times = [0.1 + k * 0.5004 for k in range(12)]
        ph = groove.beat_phase(times, 0.5)
        fit = groove.fit_grid(times, 0.5, ph)
        self.assertAlmostEqual(fit[1], 0.5004, places=5)
        self.assertEqual(fit[2], 12)
        self.assertIsNone(groove.fit_grid([0.1, 0.6], 0.5, 0.1))


@NEEDS_FFMPEG
class ComfyTemplates(unittest.TestCase):
    """The ready-made ComfyUI workflows hold what `gen` sends today."""

    def test_each_template_matches_the_command_line(self):
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import comfy_templates as ct
        self.assertEqual(sorted(p.stem for p in ct.OUT.glob("*.json")), sorted(ct.TEMPLATES))
        for name, (args, _) in ct.TEMPLATES.items():
            raw = (ct.OUT / f"{name}.json").read_text(encoding="utf-8")
            self.assertNotRegex(raw, r"[A-Za-z]:[\\\\/]|/home/|/Users/")
            nodes = {str(n["id"]): n for n in json.loads(raw)["nodes"] if n["type"] != "MarkdownNote"}
            links = {x[0]: [str(x[1]), x[2]] for x in json.loads(raw)["links"]}
            graph = ct.graph(args)
            self.assertEqual(set(nodes), set(graph), name)
            for k, n in graph.items():
                self.assertEqual(nodes[k]["type"], n["class_type"])
                linked = {i["name"]: links[i["link"]] for i in nodes[k]["inputs"] if i.get("link")}
                self.assertEqual(linked, {i: v for i, v in n["inputs"].items() if isinstance(v, list)}, (name, k))
                for i, v in n["inputs"].items():
                    if not isinstance(v, list):
                        self.assertIn(v, nodes[k]["widgets_values"], f"{name}: node {k} {i}; run scripts/comfy_templates.py")


class Carry(unittest.TestCase):
    """A short played melody becomes the piece it opens."""
    TUNES = {3: "B4:1 A4:1 D5:2", 4: "B4:1.5 A4:0.5 D5:1 F4:1", 6: "A4:1.5 F4:0.5 B4:2 A4:1.5 F4:0.5 B4:2",
             8: "D5:1 D4:1 A4:1 B4:1 D5:1 D4:1 A4:1 D4:1", 12: "D4:1 B4:1 F4:2 D4:1 B4:1 F4:2 F4:1 B4:1 D4:2 D4:1 B4:1 F4:2"}

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="mw_carry_test_"))

    def melody(self, **over):
        notes = [{"midi": p, "beats": 1.0} for p in (69, 62, 65, 71)]
        d = dict({"format": "played-melody", "version": 1, "tonic": "D4", "mode": "dorian", "bpm": 240, "meter": [4, 4], "notes": notes,
                  "instrument": "harp", "bloom_bars": 1, "timing_s": {"bleed": 0.5}, "files": {"trigger": "t.wav", "bloom": "b.wav"}}, **over)
        (self.dir / "a.melody.json").write_text(json.dumps(d), encoding="utf-8")
        return self.dir / "a.melody.json"

    def test_every_length_keeps_the_tune_and_stays_in_the_mode(self):
        for count, tune in self.TUNES.items():
            code, d = run("carry", "--play", tune, "--check", "--name", "n%d" % count, "--out", self.dir)
            self.assertEqual(code, 0, d)
            self.assertEqual(d["checks"]["notes_outside_mode"], [], count)
            self.assertEqual(d["checks"]["too_long"], [], count)
            self.assertTrue(d["checks"]["ends_open"], count)
            self.assertEqual((d["bars"], len(d["chords"])), (d["section_bars"] * 4,) * 2)
            lead = next(x for x in Path(d["score"]).read_text(encoding="utf-8").splitlines() if x.startswith("part lead"))
            body = lead.split(": ", 1)[1].split()
            want = [(p, float(b)) for p, b in (x.split(":") for x in tune.split())]
            got = [(p, float(b)) for p, b in (x.split(":") for x in body)]
            self.assertEqual(got[:count], want)
            self.assertNotEqual(got[count][0], "-")  # the answer follows at once

    def test_sharps_survive_the_score(self):
        s = mw.notation.parse_mws("# a comment\nmelody: F#4:1 C#5:1 # the end\n")
        self.assertEqual([n.pitch for n in s.tracks[0].notes], [66, 73])
        code, d = run("arrange", "--parts", "pad", "--chords", "F#m D", "--bars", "2", "--out", self.dir / "s.mws")
        self.assertEqual(code, 0, d)
        code, d = run("carry", "--play", "F#4:1 D4:1 A4:1", "--mode", "lydian", "--meter", "3", "--check", "--out", self.dir)
        self.assertEqual((code, d["checks"]["notes_outside_mode"]), (0, []), d)

    def test_audio_handoff_and_demo(self):
        src = self.melody()
        lavfi("sine=frequency=440:duration=1", self.dir / "t.wav")
        lavfi("sine=frequency=587:duration=1.5", self.dir / "b.wav")
        code, d = run("carry", src, "--sections", "1", "--synth", "builtin", "--out", self.dir / "out")
        self.assertEqual(code, 0, d)
        h = json.loads(Path(d["handoff"]).read_text(encoding="utf-8"))
        self.assertEqual((h["music_at_s"], h["loop_s"], h["bleed_s"]), (1.0, 4.0, 0.5))
        for part in ("enter", "loop", "demo"):  # 24-bit files carry a header that wave reads only from Python 3.12
            ff("-i", d["files"][part], "-c:a", "pcm_s16le", self.dir / (part + "16.wav"))
            d["files"][part] = self.dir / (part + "16.wav")
        for part in ("enter", "loop"):
            self.assertAlmostEqual(wav_seconds(d["files"][part]), 4.0, places=3)
        self.assertAlmostEqual(wav_seconds(d["files"]["demo"]), 1 + 1 + 4 + 4, places=2)  # tune, effect, first pass, one loop

        def ends(path):
            with wave.open(str(path), "rb") as w:
                raw, size = w.readframes(w.getnframes()), w.getsampwidth()
            return [int.from_bytes(x, "little", signed=True) / 2.0 ** (8 * size - 1) for x in (raw[:size], raw[-2 * size:-size])]
        first, last = ends(d["files"]["loop"])
        _, before = ends(d["files"]["enter"])  # the sample that stands before the loop's first one in the unbroken render
        self.assertAlmostEqual(last, before, delta=0.002)

    def test_a_missing_sound_is_said_and_stop_ends_at_home(self):
        code, d = run("carry", self.melody(), "--sections", "1", "--shape", "stop", "--synth", "builtin", "--out", self.dir / "out")
        self.assertEqual(code, 0, d)
        self.assertIn("no demo", d["warnings"][-1])
        self.assertEqual((d["chords"][-2:], d["loop_s"], sorted(d["files"])), (["D", "D"], None, ["leadin", "song"]))

    def test_refusals(self):
        self.assertFalse(run("carry", "--out", self.dir)[1]["ok"])
        self.assertFalse(run("carry", "--play", "A4 B4", "--out", self.dir)[1]["ok"])
        self.assertIn("version 1", run("carry", self.melody(version=2), "--out", self.dir)[1]["error"])
        self.assertIn("field", run("carry", self.melody(bpm=None), "--out", self.dir)[1]["error"])
        code, d = run("carry", "--play", "C#4 F4 A4", "--check", "--out", self.dir)
        self.assertIn("C#4", d["warnings"][0])


if __name__ == "__main__":
    unittest.main(verbosity=1)
