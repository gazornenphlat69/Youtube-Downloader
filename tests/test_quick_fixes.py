"""Config checks and list-line warnings in ytdl.py (no network, temp folders only)."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401
import ytdl


def write_config(text):
    path = Path(tempfile.mkdtemp()) / "config.yaml"
    path.write_text(text, encoding="utf-8")
    return path


class ConfigChecksTests(unittest.TestCase):
    def test_defaults_are_accepted(self):
        cfg = ytdl.Config(write_config("download: {}\n"))
        self.assertEqual(cfg.workers, 3)
        self.assertEqual(cfg.min_date, "")

    def test_workers_out_of_range_gives_a_plain_message(self):
        with self.assertRaises(ValueError) as ctx:
            ytdl.Config(write_config("download:\n  workers: 0\n"))
        self.assertIn("'workers' must be between 1 and 8", str(ctx.exception))

    def test_workers_not_a_number_gives_a_plain_message(self):
        with self.assertRaises(ValueError) as ctx:
            ytdl.Config(write_config("download:\n  workers: three\n"))
        self.assertIn("'workers' must be a number", str(ctx.exception))

    def test_sleep_min_bigger_than_max_is_refused(self):
        with self.assertRaises(ValueError) as ctx:
            ytdl.Config(write_config("download:\n  sleep_min: 20\n  sleep_max: 10\n"))
        self.assertIn("'sleep_min' (20) is bigger than 'sleep_max' (10)", str(ctx.exception))

    def test_min_date_must_be_eight_digits_or_blank(self):
        with self.assertRaises(ValueError):
            ytdl.Config(write_config("download:\n  min_date: 2026-01-01\n"))
        cfg = ytdl.Config(write_config("download:\n  min_date: 20260101\n"))
        self.assertEqual(cfg.min_date, "20260101")

    def test_negative_free_space_is_refused(self):
        with self.assertRaises(ValueError):
            ytdl.Config(write_config("download:\n  min_free_gb: -1\n"))


class ListLineTests(unittest.TestCase):
    def read(self, text):
        path = Path(tempfile.mkdtemp()) / "Music.txt"
        path.write_text(text, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            urls = ytdl.read_urls(path)
        return urls, out.getvalue()

    def test_known_format_is_kept_without_warning(self):
        urls, printed = self.read("https://youtu.be/AAA wav\n")
        self.assertEqual(urls, [("https://youtu.be/AAA", "wav")])
        self.assertEqual(printed, "")

    def test_unknown_format_warns_and_falls_back(self):
        urls, printed = self.read("https://youtu.be/AAA wavv\n")
        self.assertEqual(urls, [("https://youtu.be/AAA", None)])
        self.assertIn("Music.txt", printed)
        self.assertIn("https://youtu.be/AAA", printed)
        self.assertIn("'wavv'", printed)


if __name__ == "__main__":
    unittest.main()
