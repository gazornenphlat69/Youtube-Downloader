"""Web fixes: Test a link only fetches YouTube, and failed title lookups back off."""
import json
import socket
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from tests import helpers  # noqa: F401
import web_server

PASTE_ERROR = "Paste a full YouTube link (starting with https://)."


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Runner:
    link_opts = {}


class TestLinkHostTests(unittest.TestCase):
    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.port = free_port()
        self.srv, _ = web_server.start(Runner(), {"host": "127.0.0.1", "port": self.port},
                                       tmp / "state", tmp / "lists", tmp / "tray.log",
                                       log=lambda *a: None)
        self.base = f"http://127.0.0.1:{self.port}"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def post_link(self, url):
        req = urllib.request.Request(
            self.base + "/api/test-link", data=json.dumps({"url": url}).encode(),
            headers={"Host": f"127.0.0.1:{self.port}", "Origin": self.base,
                     "Content-Type": "application/json", "X-YTDL": "1"}, method="POST")
        return json.load(urllib.request.urlopen(req, timeout=10))

    def test_other_sites_are_refused_without_fetching(self):
        with mock.patch.object(web_server.subprocess, "run") as run:
            for url in ["https://example.com/video", "https://youtube.com.evil.example/x",
                        "https://evil.example/?u=youtube.com", "ftp://youtube.com/x"]:
                res = self.post_link(url)
                self.assertFalse(res["ok"])
                self.assertEqual(res["error"], PASTE_ERROR, url)
            run.assert_not_called()

    def test_youtube_links_are_allowed_through(self):
        with mock.patch.object(web_server.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stdout="A title\n", stderr="")
            for url in ["https://www.youtube.com/watch?v=AAA", "https://youtu.be/AAA",
                        "https://m.youtube.com/watch?v=AAA"]:
                res = self.post_link(url)
                self.assertTrue(res["ok"], url)
            self.assertEqual(run.call_count, 3)


class TitleBackOffTests(unittest.TestCase):
    def test_failed_lookups_wait_longer_each_time(self):
        tmp = Path(tempfile.mkdtemp())
        app = web_server.WebApp(Runner(), tmp / "state", tmp / "lists", tmp / "tray.log",
                                lambda *a: None)
        app.titles_file = tmp / "titles.json"
        url = "https://www.youtube.com/channel/UCxyz"
        gaps = []
        with mock.patch.object(web_server.fc, "fetch_title", return_value=None), \
                mock.patch.object(web_server.fc, "save_titles"):
            for _ in range(3):
                app.title_retry.pop(url, None)
                with app.title_lock:
                    app.title_queue.append(url)
                app._title_worker()
                gaps.append(round((app.title_retry[url] - web_server.time.time()) / 60))
        self.assertEqual(gaps, [10, 20, 40])


if __name__ == "__main__":
    unittest.main()
