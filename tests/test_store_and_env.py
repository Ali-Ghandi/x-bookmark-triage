import os
import tempfile
import unittest
from pathlib import Path

from bookmark_triage import config, store


class EnvAndStoreTests(unittest.TestCase):
    def test_load_dotenv_skips_comments_and_does_not_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text(
                "# comment\nX_CLIENT_ID=fromfile\nEMPTY=\nQUOTED=\"abc\"\n",
                encoding="utf-8",
            )
            os.environ.pop("X_CLIENT_ID", None)
            loaded = config.load_dotenv(path)
            self.assertEqual(loaded["X_CLIENT_ID"], "fromfile")
            self.assertEqual(loaded["QUOTED"], "abc")
            os.environ["X_CLIENT_ID"] = "already"
            path.write_text("X_CLIENT_ID=newvalue\n", encoding="utf-8")
            config.load_dotenv(path)
            self.assertEqual(os.environ["X_CLIENT_ID"], "already")
            os.environ.pop("X_CLIENT_ID", None)

    def test_token_keeps_prior_refresh_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            store.save_token(data_dir, {"access_token": "a1", "refresh_token": "r1"})
            store.save_token(data_dir, {"access_token": "a2"})
            saved = store.load_token(data_dir)
            self.assertEqual(saved["access_token"], "a2")
            self.assertEqual(saved["refresh_token"], "r1")

    def test_read_ids_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            store.save_read_ids(data_dir, {"2", "1", "2"})
            self.assertEqual(store.load_read_ids(data_dir), {"1", "2"})


if __name__ == "__main__":
    unittest.main()
