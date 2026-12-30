import sys, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import verify

class CrossCheck(unittest.TestCase):
    def run_check(self, full, second):
        p = {"mw": 100, "country": "Italy", "extracted_by": "Gemini"}
        answers = [verify.Verdict(supported=["country"], contradicted=["mw"]), second]
        with mock.patch.object(verify.llm, "available_providers", return_value=["Groq", "OpenRouter", "Gemini"]), \
             mock.patch.object(verify.llm, "ask_json", side_effect=answers):
            verify.check(p, "text", full)
        return p

    def test_two_checkers_agree(self):
        p = self.run_check(True, verify.Verdict(contradicted=["mw"]))
        self.assertIsNone(p["mw"]); self.assertEqual(p["verify_status"], "Corrected")

    def test_split_or_headline_keeps_value(self):
        for p in (self.run_check(True, verify.Verdict(supported=["mw"])),
                  self.run_check(False, verify.Verdict(contradicted=["mw"]))):
            self.assertEqual(p["mw"], 100); self.assertEqual(p["verify_status"], "Needs review")

if __name__ == "__main__":
    unittest.main()
