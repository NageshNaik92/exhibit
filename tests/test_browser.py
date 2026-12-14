import http.server
import threading
import unittest
from unittest import mock

from tests.helpers import cli, temp_dir, write

from exhibit_core import browser
from exhibit_core.browser import BrowserError, screenshot
from exhibit_core.docx import picture_size

PAGE = """<!doctype html><title>Orders</title><meta name="viewport" content="width=device-width">
<h1>Orders</h1><button id="export" onclick="setTimeout(() => document.body.insertAdjacentHTML('beforeend', '<p id=done>Exported 3 orders</p>'), 300)">
Export</button><div style="height: 2000px"></div><p hidden id="never">Hidden</p>"""


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        found = self.path == "/orders"
        self.send_response(200 if found else 404)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write((PAGE if found else "<h1>Not found</h1>").encode("utf-8"))

    def log_message(self, *args):
        pass


class NoBrowserTest(unittest.TestCase):
    def test_says_so_and_saves_nothing(self):
        folder = temp_dir(self)
        page = write(folder / "page.html", PAGE)
        with mock.patch.dict(browser.os.environ, {"EXHIBIT_BROWSER": str(folder / "none")}):
            self.assertIsNone(browser.find_browser())
            done = cli(folder, "shot", str(page), "a.png")
        self.assertEqual(done.returncode, 1)
        self.assertIn("no browser found", done.stderr)
        self.assertFalse((folder / "a.png").exists())


@unittest.skipUnless(browser.find_browser(), "no browser installed")
class ScreenshotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.site = "http://127.0.0.1:%d" % cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.out = temp_dir(self) / "shots" / "a.png"

    def size(self):
        return picture_size(self.out.read_bytes())

    def test_page(self):
        about = screenshot(self.site + "/orders", self.out, timeout=60)
        self.assertEqual((about["title"], self.size()), ("Orders", (1280, 800)))

    def test_click_then_wait(self):
        about = screenshot(self.site + "/orders", self.out, clicks=["#export"], wait="#done", timeout=60)
        self.assertIn("Exported 3 orders", about["text"])

    def test_phone_and_whole_page(self):
        screenshot(self.site + "/orders", self.out, viewport="mobile", timeout=60)
        self.assertEqual(self.size(), (780, 1688))
        screenshot(self.site + "/orders", self.out, full=True, timeout=60)
        self.assertGreater(self.size()[1], 2000)

    def test_problems_are_explained_and_nothing_is_saved(self):
        for url, options, wanted in (
            (self.site + "/missing", {}, "HTTP 404"),
            ("http://127.0.0.1:1/", {}, "Is the app running"),
            (self.site + "/orders", {"wait": "#never"}, "nothing visible on the page matches #never"),
            (self.site + "/orders", {"clicks": ["##"]}, "isn't a valid CSS selector"),
            ("nothing.html", {}, "isn't a file"),
            ("javascript://x", {}, "must start with"),
        ):
            with self.subTest(url=url, options=options):
                self.assertRaisesRegex(BrowserError, wanted, screenshot, url, self.out, timeout=60, **options)
                self.assertFalse(self.out.exists())

    def test_command(self):
        folder = temp_dir(self)
        done = cli(folder, "shot", self.site + "/orders", "orders.png")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Saved orders.png (1280 x 800)", done.stdout)
        self.assertIn("open the picture and look", done.stdout)
        self.assertTrue((folder / "orders.png").is_file())


if __name__ == "__main__":
    unittest.main()
