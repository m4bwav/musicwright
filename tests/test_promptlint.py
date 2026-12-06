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

if __name__ == "__main__":
    unittest.main()
