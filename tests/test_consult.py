import io, json, sys, unittest, urllib.error
from collections import Counter
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import fetch_consult as f

GYM, WHY = "헬스장", "계약해제.해지/위약금"
TABLE = {"gym": {"group": "다니는 곳", "items": [GYM]}}


def answer(items, total=None, code="00"):
    return json.dumps({"response": {"header": {"resultCode": code}, "body": {"totalCount": len(items) if total is None else total, "items": {"item": items}}}})


def one(why=WHY, month="202611", item=GYM):
    return {"rcptYm": month, "prdlstSclasNm": item, "dscsnCnClNm": why, "sxdstnNm": "여성", "ageCdNm": "30 - 39세", "areaCdNm": "서울특별시"}


class Month(unittest.TestCase):
    def test_reads_every_page_and_keeps_only_item_and_reason(self):
        pages = {1: [one(), one("청약철회")], 2: [one()]}
        got = f.month("202611", lambda m, p: answer(pages[p], 3), wait=lambda s: None)
        self.assertEqual(got, Counter({(GYM, WHY): 2, (GYM, "청약철회"): 1}))

    def test_stops_when_the_count_or_the_month_is_wrong(self):
        for pages in ([answer([one()], 2), answer([], 2)], [answer([one()], 2), answer([one()], 3)], [answer([one(month="202610")])], [answer([one()] * 3, 2)]):
            with self.assertRaises(f.Stop):
                f.month("202611", lambda m, p: pages[p - 1], wait=lambda s: None)

    def test_an_error_page_is_not_data(self):
        for body in ("<cmmMsgHeader>SERVICE_KEY_IS_NOT_REGISTERED_ERROR</cmmMsgHeader>", answer([], 0, "30"), "[]", "{}"):
            with self.assertRaises(f.Stop):
                f.rows(body)

    def test_the_key_is_never_in_an_error(self):
        err = urllib.error.HTTPError("https://x?serviceKey=SECRET", 500, "SECRET", {}, io.BytesIO(b""))
        for e in (err, urllib.error.URLError("SECRET")):
            with mock.patch("urllib.request.urlopen", side_effect=e), self.assertRaises(f.Stop) as c:
                f.ask("SECRET", "202611", 1)
            self.assertNotIn("SECRET", str(c.exception))
            self.assertTrue(c.exception.__suppress_context__)

    def test_months_cross_the_year(self):
        self.assertEqual(f.months("202611", "202702"), ["202611", "202612", "202701", "202702"])


class Shape(unittest.TestCase):
    def test_share_order_and_what_is_left_out(self):
        n = Counter({(GYM, WHY): 20, (GYM, "청약철회"): 6, (GYM, f.SKIP): 14, (GYM, ""): 5, ("소파", "청약철회"): 60})
        d = f.shape(n, {"gym": "헬스장"}, TABLE, ["202611"])
        c = d["categories"]["gym"]
        self.assertEqual((d["total"], c["n"], c["few"]), (100, 40, True))          # 까닭이 빈 상담은 세지 않는다
        self.assertEqual([(t["why"], t["n"], t["pct"], t["all"]) for t in c["top"]], [("계약 해제 · 해지, 위약금", 20, 50, 20), ("청약 철회", 6, 15, 66)])

    def test_a_category_with_few_cases_is_not_shown(self):
        for n, shown in ((29, 0), (30, 1)):
            self.assertEqual(len(f.shape(Counter({(GYM, WHY): n}), {"gym": "헬스장"}, TABLE, ["202611"])["categories"]), shown)

    def test_names_cannot_become_tags(self):
        d = f.shape(Counter({(GYM, WHY): 30}), {"gym": "<b>x</b>"}, TABLE, ["202611"])
        self.assertNotIn("<b>x</b>", f.section(d))


class Published(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((ROOT / "site/data/consult.json").read_text(encoding="utf-8"))
        self.page = (ROOT / "site/index.html").read_text(encoding="utf-8")

    def test_every_category_is_ours_and_every_reason_has_a_check(self):
        ours = json.loads((ROOT / "categories.json").read_text(encoding="utf-8"))
        table = json.loads((ROOT / "consult_map.json").read_text(encoding="utf-8"))
        self.assertLessEqual(set(self.d["categories"]) | set(table), set(ours))
        for c in self.d["categories"].values():
            self.assertGreaterEqual(c["n"], f.LEAST)
            self.assertEqual(len(c["top"]), 3)
            self.assertTrue(all(t["check"] for t in c["top"]))

    def test_the_page_shows_the_same_numbers_and_the_source(self):
        text = self.page.split("<!-- 상담 시작 -->")[1].split("<!-- 상담 끝 -->")[0].strip()
        self.assertEqual(text, f.section(self.d))
        self.assertIn(f.PAGE, text)

    def test_no_brand_name_and_no_person_in_the_consult_data(self):
        raw = json.dumps(self.d, ensure_ascii=False)
        for p in (ROOT / "site/data/c").glob("*.json"):
            for b in json.loads(p.read_text(encoding="utf-8"))["brands"]:
                if len(b["name"]) > 3:
                    self.assertNotIn(b["name"], raw)
        for w in ("여성", "남성", "서울", "세\""):
            self.assertNotIn(w, raw)


if __name__ == "__main__":
    unittest.main()
