import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import os
import requests
from telegram import send_document


class TelegramTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "demo.pdf"
        self.path.write_bytes(b"%PDF-1.4 demo payload")
        self.ledger = Path(self.temp.name) / "ledger.sqlite3"
        self.env = patch.dict(os.environ, {
            "TELEGRAM_SEND_ENABLED": "true",
            "TELEGRAM_BOT_TOKEN": "fake-token",
            "TELEGRAM_CHAT_ID": "123456"
        })
        self.env.start()
        self.addCleanup(self.env.stop)

    @patch("telegram.requests.post")
    def test_success_and_duplicate(self, post):
        post.return_value = Mock(ok=True, status_code=200)
        post.return_value.json.return_value = {"ok": True, "result": {"message_id": 42}}
        result = send_document(self.path, "test", ledger=self.ledger)
        self.assertEqual(result["status"], "ACEITO_PELO_TELEGRAM")
        self.assertEqual(result["message_id"], 42)
        self.assertEqual(post.call_args.kwargs["data"]["chat_id"], "123456")
        self.assertEqual(send_document(self.path, "test", ledger=self.ledger)["status"], "DUPLICADO_BLOQUEADO")
        post.assert_called_once()

    @patch("telegram.requests.post")
    def test_disabled(self, post):
        with patch.dict(os.environ, {"TELEGRAM_SEND_ENABLED": "false"}):
            self.assertEqual(send_document(self.path, "test", ledger=self.ledger)["status"], "ENVIO_DESABILITADO")
        post.assert_not_called()

    @patch("telegram.requests.post", side_effect=requests.Timeout("private url"))
    def test_uncertain_and_no_retry(self, post):
        result = send_document(self.path, "test", ledger=self.ledger)
        self.assertEqual(result["status"], "ENVIO_INCERTO")
        self.assertNotIn("private url", str(result))
        self.assertEqual(send_document(self.path, "test", ledger=self.ledger)["status"], "DUPLICADO_BLOQUEADO")
        post.assert_called_once()

    @patch("telegram.requests.post")
    def test_rejected(self, post):
        post.return_value = Mock(ok=False, status_code=403)
        post.return_value.json.return_value = {"ok": False, "error_code": 403}
        self.assertEqual(send_document(self.path, "test", ledger=self.ledger)["status"], "REJEITADO")

    @patch("telegram.requests.post")
    def test_invalid_pdf(self, post):
        self.path.write_bytes(b"not PDF")
        with self.assertRaises(ValueError):
            send_document(self.path, "test", ledger=self.ledger)
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
