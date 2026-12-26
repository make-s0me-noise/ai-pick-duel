import io
import json
import shutil
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import check_site


class Check(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        shutil.copytree(ROOT / "site", Path(t.name) / "site")
        self.data = Path(t.name) / "site" / "data"
        self.week = json.loads((self.data / "index.json").read_text(encoding="utf-8"))["week"]

    def test_the_repository_data_is_whole_and_of_one_week(self):
        self.assertEqual(check_site.problems(self.data), (self.week, []))

    def test_missing_or_mixed_weeks_are_caught(self):
        one, two = sorted((self.data / "c").glob("*.json"))[:2]
        one.unlink()
        d = json.loads(two.read_text(encoding="utf-8"))
        two.write_text(json.dumps({**d, "week": "2026-01-04"}), encoding="utf-8")
        page = self.data.parent / "index.html"
        page.write_text(page.read_text(encoding="utf-8").replace(self.week, "2026-01-04"), encoding="utf-8")
        self.assertEqual(len(check_site.problems(self.data)[1]), 3)

    def test_an_older_week_never_replaces_the_public_page(self):
        run = lambda now: check_site.main(["주소"], read=lambda url: now)
        self.assertEqual([run("2020-01-05"), run(self.week), run(""), run("2099-01-04")], [0, 0, 0, 1])

        def broken(url):
            raise RuntimeError("못 읽음")
        self.assertEqual(check_site.main(["주소"], read=broken), 1)

    def test_only_a_missing_page_counts_as_never_published(self):
        def says(what):
            def opener(url, timeout):
                if isinstance(what, int):
                    raise urllib.error.HTTPError(url, what, "x", None, None)
                return io.BytesIO(what)
            return lambda: check_site.public_week("u", wait=0, opener=opener)
        self.assertEqual(says(404)(), "")
        self.assertEqual(says(b'{"week":"2026-12-20"}')(), "2026-12-20")
        for x in (500, b"<html>", b'{"week":"soon"}'):
            with self.assertRaises(RuntimeError):
                says(x)()


if __name__ == "__main__":
    unittest.main()
