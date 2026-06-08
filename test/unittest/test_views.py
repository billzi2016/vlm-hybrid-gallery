from unittest.mock import patch

from django.test import TestCase


class IndexViewTests(TestCase):
    @patch("web.views.photo_service.list_photos", return_value=[])
    def test_index_page_renders(self, _mock_list_photos):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "智能相册")
