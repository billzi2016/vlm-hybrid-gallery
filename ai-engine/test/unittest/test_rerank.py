import sys
import unittest
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from rerank import compute_dynamic_threshold, find_elbow_index  # noqa: E402


class RerankTest(unittest.TestCase):
    def test_find_elbow_index(self):
        scores = [0.83, 0.81, 0.80, 0.78, 0.52, 0.50]
        self.assertEqual(find_elbow_index(scores), 3)

    def test_dynamic_threshold_not_below_base(self):
        threshold = compute_dynamic_threshold([0.60, 0.58, 0.57], 0.45)
        self.assertGreaterEqual(threshold, 0.45)


if __name__ == "__main__":
    unittest.main()
