from unittest.mock import patch

from django.test import TestCase


class ApiTests(TestCase):
    @patch("web.api.photo_service.list_photos", return_value=[])
    def test_list_photos_endpoint(self, _mock_list_photos):
        response = self.client.get("/api/photos")
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"items": []})

    @patch("web.api.search_service.search", return_value={"query_mode": "photo", "results": []})
    def test_search_endpoint(self, _mock_search):
        response = self.client.post(
            "/api/search",
            data='{"query":"找药盒"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"query_mode": "photo", "results": []})
