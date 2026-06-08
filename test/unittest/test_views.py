from unittest.mock import patch

from django.test import TestCase


class IndexViewTests(TestCase):
    @patch("web.views.photo_service.list_photos", return_value=[])
    @patch(
        "web.views.photo_service.paginate_photos",
        return_value={
            "items": [],
            "current_page": 1,
            "total_pages": 1,
            "total_items": 0,
            "page_numbers": [1],
            "has_previous": False,
            "has_next": False,
            "previous_page": 1,
            "next_page": 1,
            "start_index": 0,
            "end_index": 0,
        },
    )
    def test_index_page_renders(self, _mock_paginate_photos, _mock_list_photos):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "智能相册")

    @patch(
        "web.views.photo_service.paginate_photos",
        return_value={
            "items": [],
            "current_page": 2,
            "total_pages": 5,
            "total_items": 300,
            "page_numbers": [1, 2, 3, 4, 5],
            "has_previous": True,
            "has_next": True,
            "previous_page": 1,
            "next_page": 3,
            "start_index": 101,
            "end_index": 200,
        },
    )
    def test_index_page_passes_page_parameter(self, mock_paginate_photos):
        response = self.client.get("/?page=2")
        self.assertEqual(response.status_code, 200)
        mock_paginate_photos.assert_called_once_with(page=2, page_size=100)
