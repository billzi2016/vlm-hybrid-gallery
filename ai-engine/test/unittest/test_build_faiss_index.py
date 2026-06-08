import sys
import unittest
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from build_faiss_index import build_faiss_index  # noqa: E402


class BuildFaissIndexImportTest(unittest.TestCase):
    def test_build_faiss_index_is_callable(self):
        self.assertTrue(callable(build_faiss_index))


if __name__ == "__main__":
    unittest.main()
