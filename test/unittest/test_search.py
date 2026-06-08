from unittest.mock import patch

from django.test import SimpleTestCase

from web.services import search_service


class SearchServiceTests(SimpleTestCase):
    @patch("web.services.search_service.photo_service.serialize_photo_item")
    @patch("web.services.search_service.ai_engine_bridge.search")
    def test_search_result_is_serialized(self, mock_bridge_search, mock_serialize):
        mock_bridge_search.return_value = {
            "query_mode": "photo",
            "results": [{"relative_path": "photos/demo.jpg", "final_score": 0.9, "embedding_score": 0.8}],
        }
        mock_serialize.return_value = {"relative_path": "photos/demo.jpg", "image_url": "/photo/photos/demo.jpg"}

        payload = search_service.search("demo")
        self.assertEqual(payload["query_mode"], "photo")
        self.assertEqual(len(payload["results"]), 1)
