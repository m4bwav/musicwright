"""Tests for sonify.py. Run: python tests/test_sonify.py (standard library, no ffmpeg)."""
import array, io, json, math, os, pathlib, sys, tempfile, unittest, wave
from contextlib import redirect_stdout

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "skills" / "musicwright" / "scripts"))
import sonify as so  # noqa: E402


def heard(x, at, size=2048, low=90, high=1000):
    """MIDI pitch heard at a sample, by normalised autocorrelation: knows nothing of how the sound was made."""
    seg = x[at:at + size]
    lags = range(int(so.RATE / high), int(so.RATE / low))
    def r(lag):
        a, b = seg[:size - lag:4], seg[lag::4]
        den = math.sqrt(sum(v * v for v in a) * sum(v * v for v in b)) or 1.0
        return sum(p * q for p, q in zip(a, b)) / den
    rs = [r(k) for k in lags]
    top = max(rs)
    k = next(i for i, v in enumerate(rs) if v > 0.93 * top and (i == 0 or v >= rs[i - 1]) and (i + 1 == len(rs) or v >= rs[i + 1]))
    return 69 + 12 * math.log2(so.RATE / lags[k] / 440)


class Sonify(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = so.main(list(args))
        return code, json.loads(out.getvalue())

    def test_ladder_and_keys(self):
        self.assertEqual(so.ladder("A minor pentatonic", 45, 1), [45, 48, 50, 52, 55, 57])
        self.assertEqual(so.parse_key("Bb"), (10, "major"))
        self.assertEqual(so.parse_key("f# Dorian"), (6, "dorian"))
        self.assertEqual(so.parse_key("Cb"), (11, "major"))
        for bad in ("H minor", "A blues", "", "A#b"):
            with self.assertRaises(ValueError):
                so.parse_key(bad)

    def test_the_sound_follows_the_numbers(self):
        col = [math.sin(i / 7.0) + 0.3 * math.sin(i / 2.9) for i in range(80)]
        left, _, rep = so.play([("x", col)], key="D dorian", low=50, octaves=2, seconds=6)
        self.assertEqual(rep["problems"], [])
        spots = range(4000, len(left) - 4000, 9000)
        got = [heard(left, i) for i in spots]
        want = [so.at_time(list(range(80)), col, (i + 1024) / len(left) * 79) for i in spots]
        self.assertGreater(so.rank_corr(got, want), 0.95)
        steady = [g for g, i in zip(got, spots) if abs(g - heard(left, i + 1500)) < 0.05]  # not in the middle of a glide
        self.assertGreater(len(steady), 0.4 * len(got))
        self.assertTrue(all((round(g) - 2) % 12 in so.MODES["dorian"] for g in steady), got)

    def test_brightness_and_plucks(self):
        def edge(x):  # energy of the difference against the energy: more treble, higher
            return sum((a - b) ** 2 for a, b in zip(x, x[1:])) / sum(a * a for a in x)
        flat = [("x", [0, 1, 0, 1])]
        left, _, rep = so.play(flat, bright=[0, 0, 0, 1, 1, 1], hits=[0, 0, 1, 1, 2, 2, 2], seconds=4)
        n = len(left)
        self.assertGreater(edge(left[int(n * .8):]), 5 * edge(left[int(n * .05):int(n * .25)]))
        self.assertEqual(rep["plucks"], 2)

    def test_no_clicks_and_no_clipping(self):
        left, right, rep = so.play([("a", [0, 9, 2, 7, 1]), ("b", [5, 5, 0, 9, 9])], bright=[0, 1, 0, 1], seconds=3)
        self.assertLessEqual(max(map(abs, left)), so.TOP + 1e-6)
        self.assertEqual((left[0], right[0]), (0, 0))
        jumps = sorted(abs(a - b) for a, b in zip(left, left[1:]))
        self.assertLess(jumps[-1], 3 * jumps[int(len(jumps) * 0.999)])

    def test_a_note_holds_while_the_value_trembles(self):
        self.assertEqual(set(so.to_steps([0.52 + 0.01 * (-1) ** i for i in range(50)], 16)), {8})
        self.assertEqual(so.to_steps([0, 0.5, 1], 11), [0, 5, 10])

    def test_problems_are_named(self):
        rep = so.play([("still", [3, 3, 3]), ("wild", [0, 1] * 60)], seconds=2)[2]["problems"]
        self.assertTrue(any("never changes" in p for p in rep) and any("a blur" in p for p in rep), rep)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            wav, data = os.path.join(d, "a.wav"), os.path.join(d, "a.csv")
            code, rep = self.run_cli("demo", "--voices", "2", "--seconds", "2", "--csv", data, "--out", wav)
            self.assertEqual((code, rep["seconds"]), (0, 2.0))
            with wave.open(wav, "rb") as w:
                self.assertEqual((w.getnchannels(), w.getframerate(), w.getnframes()), (2, so.RATE, 2 * so.RATE))
            code, again = self.run_cli("map", data, "--pitch", "y1,y2", "--bright", "crowding", "--hit", "collisions",
                                       "--range", "0,1", "--seconds", "2", "--out", wav)
            self.assertEqual((code, again["voices"]), (0, rep["voices"]))
            for args in (["map", data, "--pitch", "nope"], ["map", "no.csv", "--pitch", "y1"], ["demo", "--voices", "0"],
                         ["demo", "--seconds", "nan"], ["map", data, "--pitch", "y1", "--range", "1,1"], ["demo", "--key", "Q"]):
                code, rep = self.run_cli(*args, "--out", wav)
                self.assertEqual((code, rep["ok"]), (1, False), args)
            code, rep = self.run_cli("demo", "--seconds", "1", "--out", os.path.join(d, "no", "a.wav"))
            self.assertEqual(code, 1)

    def test_uneven_time_steps(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.csv")
            pathlib.Path(p).write_text("t,v,label\n0,0,a\n1,10,b\n4,40,c\n", encoding="utf-8")
            self.assertEqual(so.read_csv(p, "t"), {"v": [0.0, 10.0, 20.0, 30.0, 40.0]})
            pathlib.Path(p).write_text("t,v\n0,0\n0,10\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                so.read_csv(p, "t")


if __name__ == "__main__":
    unittest.main()
