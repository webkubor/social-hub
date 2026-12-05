import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from social_hub import core, server


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "data").mkdir()
        (self.root / "data" / "accounts.json").write_text(
            json.dumps({"strategy": {"core": "Example"}, "accounts": []}),
            encoding="utf-8",
        )
        self.previous = __import__("os").environ.get("SOCIAL_HUB_DATA_DIR")
        __import__("os").environ["SOCIAL_HUB_DATA_DIR"] = str(self.root)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.httpd.server_port}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        if self.previous is None:
            __import__("os").environ.pop("SOCIAL_HUB_DATA_DIR", None)
        else:
            __import__("os").environ["SOCIAL_HUB_DATA_DIR"] = self.previous
        self.temp.cleanup()

    def test_health_and_snapshot(self):
        with urllib.request.urlopen(self.base + "/api/health") as response:
            self.assertEqual(200, response.status)
        with urllib.request.urlopen(self.base + "/api/snapshot") as response:
            payload = json.load(response)
        self.assertEqual("Example", payload["strategy"])

    def test_brand_assets_served_as_svg(self):
        for path in ("/favicon.svg", "/brand/socialhub-mark-dark.svg"):
            with urllib.request.urlopen(self.base + path) as response:
                self.assertEqual("image/svg+xml", response.headers["Content-Type"])
                self.assertIn(b"<svg", response.read())

    def test_note_requires_local_origin(self):
        request = urllib.request.Request(
            self.base + "/api/note",
            data=json.dumps({"kind": "idea", "text": "Example"}).encode(),
            headers={"Content-Type": "application/json", "Origin": "https://example.invalid"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(request)
        self.assertEqual(403, error.exception.code)
        error.exception.close()


if __name__ == "__main__":
    unittest.main()
