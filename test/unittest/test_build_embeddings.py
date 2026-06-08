import sys
import unittest
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from utils import format_query  # noqa: E402


class BuildEmbeddingsTest(unittest.TestCase):
    def test_format_query_uses_instruct_prefix(self):
        text = format_query("test instruction", "test query")
        self.assertIn("Instruct:", text)
        self.assertIn("Query:", text)


if __name__ == "__main__":
    unittest.main()
