import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from storage_json import load_index, save_index  # noqa: E402


class StorageJsonTest(unittest.TestCase):
    def test_save_and_load_index(self):
        config = {"vlm_model": "vlm", "embedding_model": "embed"}
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "index.json"
            data = {
                "version": 1,
                "vlm_model": "vlm",
                "embedding_model": "embed",
                "items": [{"id": "img_000001"}],
            }
            save_index(path, data)
            loaded = load_index(path, config)
            self.assertEqual(loaded["items"][0]["id"], "img_000001")


if __name__ == "__main__":
    unittest.main()
