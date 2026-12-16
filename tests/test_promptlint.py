import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "musicwright" / "scripts"))
from promptlint import lint

codes = lambda *a, **k: {c for c, _ in lint(*a, **k)}

class PromptLint(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(codes("warm lo-fi piano, soft drums", "[Verse]\nwalking home beneath the city light"), set())
    def test_meta(self):
        self.assertIn("caption-meta", codes("lo-fi piano, 90 bpm, A minor"))
    def test_cfg_turbo(self):
        self.assertIn("cfg-turbo", codes("x", recipe="acestep-rest", cfg=7))
        self.assertNotIn("cfg-turbo", codes("x", recipe="acestep-xl-sft", cfg=7))
    def test_tag_stack(self):
        self.assertIn("tag-stack", codes("x", "[Chorus - loud, choir, strings]"))
    def test_stretch(self):
        self.assertIn("stretched-vowel", codes("x", "I am feeeling the night tonight"))
    def test_syllables(self):
        self.assertIn("syllables", codes("x", "go"))

class NonLatin(unittest.TestCase):
    def test_japanese_skipped(self):
        self.assertNotIn("syllables", codes("x", "\u6771\u4eac\u306e\u591c\u306b"))
    def test_mixed_script_line_skipped(self):
        # a Japanese, Chinese or Korean line with an English word in it was counted on the Latin word alone
        for line in ("\u304d\u307f\u3068 dance \u3057\u305f\u3044\u3088\u308b", "\u4eca\u591c\u6211\u4eec\u4e00\u8d77 party",
                     "\uc624\ub298 \ubc24 \uc6b0\ub9ac baby"):
            self.assertNotIn("syllables", codes("x", "[Verse]\n" + line), line)
    def test_latin_line_still_checked_beside_japanese(self):
        got = lint("x", "[Chorus]\n\u304d\u307f\u3068 dance \u3057\u305f\u3044\n" + "go")
        self.assertEqual([m for c, m in got if c == "syllables"], ["line 3: about 1 syllables (6-10 sings best)"])

if __name__ == "__main__":
    unittest.main()
