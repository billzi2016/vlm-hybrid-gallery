import sys
import unittest
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from rerank import infer_query_mode  # noqa: E402


class QueryAlbumHeuristicTest(unittest.TestCase):
    def test_infer_query_mode_for_ocr_keywords(self):
        self.assertEqual(infer_query_mode("找有药名的照片"), "ocr")

    def test_infer_query_mode_for_scene_query(self):
        self.assertEqual(infer_query_mode("找海边旅行照片"), "photo")


if __name__ == "__main__":
    unittest.main()
