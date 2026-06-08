from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from web.services import index_task_service


class IndexTaskServiceTests(SimpleTestCase):
    @patch("web.services.index_task_service.threading.Thread")
    def test_create_index_task_returns_pending_task(self, mock_thread):
        mock_thread.return_value = MagicMock()
        task = index_task_service.create_index_task()
        self.assertEqual(task["status"], "pending")
        self.assertEqual(len(task["steps"]), 3)
