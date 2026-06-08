import sys
import unittest
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from scan_and_caption import build_prompt  # noqa: E402


class ScanAndCaptionTest(unittest.TestCase):
    def test_prompt_contains_expected_fields(self):
        prompt = build_prompt()
        self.assertIn("description", prompt)
        self.assertIn("ocr_text", prompt)
        self.assertIn("summary", prompt)


if __name__ == "__main__":
    unittest.main()
