from unittest.mock import patch

from django.test import SimpleTestCase

from web.services import ai_engine_bridge


class OllamaHealthTests(SimpleTestCase):
    @patch("web.services.ai_engine_bridge.load_engine_config")
    @patch("web.services.ai_engine_bridge.urllib.request.urlopen")
    def test_health_success(self, mock_urlopen, mock_load_engine_config):
        mock_load_engine_config.return_value = {
            "ollama_base_url": "http://127.0.0.1:11434",
            "vlm_model": "qwen3.6:35b",
            "embedding_model": "qwen3-embedding:8b",
        }
        mock_urlopen.return_value.__enter__.return_value.read.return_value = b'{"models":[{"name":"demo"}]}'

        payload = ai_engine_bridge.check_ollama_health()
        self.assertEqual(payload["status"], "healthy")
