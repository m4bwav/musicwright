#!/usr/bin/env python3
"""Build the ready-made ComfyUI workflows of the musicwright nodes (Browse Templates > musicwright_nodes).

  python scripts/comfy_templates.py --host 127.0.0.1:8188 [--chrome PATH]

Needs a running ComfyUI with the musicwright nodes, and Python's playwright with a Chromium or Chrome. Nothing is queued.
The graphs come from `mw.py gen --dry-run`, so a template and the command line render the same thing. The length is read
from the song itself. ComfyUI's own page turns each graph into a workflow file and back, and the way back must give the
same graph. Run it again after a change to a recipe or to source_graph(); tests/test_mw.py says when a template is behind.
"""
# harvestwright: mw-node-templates https://github.com/treehog2/ComfyUI-kukkiri tier - 2026-12-25 (idea only: a node pack ships its workflow)
import argparse
import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MW = ROOT / "skills/musicwright/scripts/mw.py"
OUT = ROOT / "skills/musicwright/comfy_nodes/musicwright_nodes/example_workflows"
SONG = "your-song.wav"
CAPTION = "warm jazz trio, upright bass, brushed drums, piano"
TITLES = {"1": "Model", "2": "Text encoders", "3": "Audio VAE", "5": "WHAT IT SHOULD SOUND LIKE", "11": "YOUR SONG", "10": "Result",
          "20": "Length of the song (frames)", "21": "Length in seconds"}
TEMPLATES = {
    "Cover a song": (["--task", "cover", "--hints", "--caption", CAPTION],
                     "Plays your song again in another style.\n\n1. Load it in **YOUR SONG**.\n2. Say the style in **WHAT IT SHOULD SOUND "
                     "LIKE**, set tempo and key to those of the song, paste the lyrics (or leave [Instrumental]).\n3. Run. Another seed gives another take."),
    "Redo a part of a song": (["--task", "repaint", "--start", "10", "--end", "20", "--caption", CAPTION],
                              "Makes one stretch of a song new and keeps the rest.\n\n1. Load it in **YOUR SONG**.\n2. Set start and end in seconds in "
                              "**WHICH PART**. Both must lie inside the song: past its end the song comes back unchanged, with no message.\n3. Describe the whole song in **WHAT IT SHOULD SOUND LIKE**, with its tempo and key.\n4. Run."),
    "Take one instrument out": (["--task", "extract", "--track", "vocals", "--recipe", "acestep-xl-base", "--caption", ""],
                                "Gives one part of a song alone.\n\n1. Load it in **YOUR SONG**.\n2. Pick the part (vocals, drums, bass, ...) as the "
                                "track_name in **WHAT IT SHOULD SOUND LIKE**; the track_name in the guider changes nothing. Pick a part that the song has: "
                                "vocals from an instrumental come out nearly silent.\n3. Set tempo and key to those of the song. Run.\n\nThe part is played anew by the model, not cut out: "
                                "for an exact stem use a separator such as Demucs."),
}
PAGE = """async ({graph, titles, note, name}) => {
  const app = window.app;
  await app.loadApiJson(graph, name);
  for (const n of app.graph._nodes) if (titles[n.id]) n.title = titles[n.id];
  app.graph.arrange(80);
  const m = window.LiteGraph.createNode("MarkdownNote");
  m.title = name; m.pos = [-420, 40]; m.size = [380, 320]; m.widgets[0].value = note;
  app.graph.add(m);
  const file = JSON.parse(JSON.stringify(app.graph.serialize()));
  await app.loadGraphData(file);
  const back = (await app.graphToPrompt()).output;
  return {file, back};
}"""


def graph(args):
    """The API graph of a dry run, with the song's own length in place of a number."""
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "a.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=30", str(src)], check=True)
        run = subprocess.run([sys.executable, str(MW), "gen", "--name", "template", "--src", str(src), "--seed", "1", "--dry-run", *args],
                             capture_output=True, text=True, encoding="utf-8")
    d = json.loads(run.stdout)
    if not d.get("jobs"):
        raise SystemExit(d.get("error") or run.stderr)
    g = d["jobs"][0]["graph"]
    g["11"]["inputs"]["audio"] = SONG
    g["10"]["inputs"]["filename_prefix"] = "musicwright/" + args[1]
    g["20"] = {"class_type": "GetAudioLatentSize", "inputs": {"latent": ["12", 0]}}
    g["21"] = {"class_type": "ComfyMathExpression", "inputs": {"expression": "a / 25", "values.a": ["20", 0]}}
    g["5"]["inputs"]["duration"] = ["21", 0]
    return g


def value(v):
    return [str(v[0]), v[1]] if isinstance(v, list) else float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v


def differences(sent, back, info):
    """What the page changed. An input it adds is fine when it holds the node's own default (the page writes all of them)."""
    out = [f"node {k} is only on one side" for k in sorted(set(sent) ^ set(back))]
    for k in sorted(set(sent) & set(back)):
        a, b, kind = sent[k]["inputs"], back[k]["inputs"], sent[k]["class_type"]
        if back[k]["class_type"] != kind:
            out.append(f"node {k}: {kind} became {back[k]['class_type']}")
            continue
        spec = {n: x for part in info[kind]["input"].values() for n, x in part.items()}
        for n in sorted(set(a) | set(b)):
            if n in a and n in b and value(a[n]) == value(b[n]):
                continue
            if n not in a:
                kinds, *opts = spec.get(n, [None])
                default = (opts[0] if opts else {}).get("default", kinds[0] if isinstance(kinds, list) else None)
                if value(b[n]) == value(default):
                    continue
            out.append(f"node {k} {kind}.{n}: {a.get(n)!r} became {b.get(n)!r}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="127.0.0.1:8188")
    ap.add_argument("--chrome", help="a Chrome or Chromium program, when playwright has none of its own")
    a = ap.parse_args(argv)
    from playwright.sync_api import sync_playwright
    host = "http://" + a.host.removeprefix("http://")
    with urllib.request.urlopen(host + "/object_info", timeout=60) as r:
        info = json.load(r)
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=a.chrome)
        page = browser.new_page(viewport={"width": 1600, "height": 900})
        page.goto(host)
        page.wait_for_function("() => !!(window.app && window.app.graph && window.LiteGraph.registered_node_types['MarkdownNote'])", timeout=120000)
        page.wait_for_timeout(3000)
        for name, (args, note) in TEMPLATES.items():
            g = graph(args)
            titles = dict(TITLES, **({"7": "WHICH PART"} if "repaint" in args else {}))
            r = page.evaluate(PAGE, {"graph": g, "titles": titles, "note": note, "name": name})
            diff = differences(g, r["back"], info)
            if diff:
                raise SystemExit(f"{name}: the workflow does not give the same graph back:\n  " + "\n  ".join(diff))
            (OUT / f"{name}.json").write_text(json.dumps(r["file"], indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
            print("ok", name, len(g), "nodes")
        browser.close()


if __name__ == "__main__":
    main()
