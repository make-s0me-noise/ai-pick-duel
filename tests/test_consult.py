import io, json, re, sys, unittest, urllib.error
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


class Published(unittest.TestCase):
    def setUp(self):
        self.d = json.loads((ROOT / "site/data/consult.json").read_text(encoding="utf-8"))
        self.page = (ROOT / "site/index.html").read_text(encoding="utf-8")
        self.js = (ROOT / "site/app.js").read_text(encoding="utf-8")

    def test_every_category_is_ours_and_every_reason_has_a_check(self):
        ours = json.loads((ROOT / "categories.json").read_text(encoding="utf-8"))
        table = json.loads((ROOT / "consult_map.json").read_text(encoding="utf-8"))
        self.assertLessEqual(set(self.d["categories"]) | set(table), set(ours))
        for c in self.d["categories"].values():
            self.assertGreaterEqual(c["n"], f.LEAST)
            self.assertEqual(len(c["top"]), 3)
            self.assertTrue(all(t["check"] for t in c["top"]))

    def test_every_reason_has_a_question_to_ask(self):
        """질문은 AI 나 매장에 묻는 말이라 '사진 남기기' 같은 내가 할 일이 섞이면 안 된다."""
        self.assertEqual(set(f.ASK), set(f.NAMES.values()))
        for g, only in f.ASK_ONLY.items():
            self.assertLessEqual(set(only), set(f.ASK), g)
            self.assertIn(g, f.CHECK)
        for c in self.d["categories"].values():
            for t in c["top"]:
                self.assertTrue(t["ask"])
                self.assertFalse(t["ask"].endswith("기"), t["ask"])

    def test_the_page_names_the_source_and_keeps_the_two_data_apart(self):
        self.assertIn(f.PAGE, self.page)
        self.assertIn("GenRank.com의 자료가 아닙니다", self.page)
        self.assertIn("회사 이름은 자료에 없어, 위 브랜드에 대한 상담이 아닙니다", self.js)
        self.assertIn("특정 브랜드의 통계가 아닙니다", self.js)
        self.assertIn("`출처: GenRank.com", self.js)              # 공모전 예선 기준: 화면에 '출처' 와 'GenRank.com' 이 나란히 (공식 안내, 12-29 확인)

    def test_no_brand_name_and_no_person_in_the_consult_data(self):
        raw = json.dumps(self.d, ensure_ascii=False)
        for p in (ROOT / "site/data/c").glob("*.json"):
            for b in json.loads(p.read_text(encoding="utf-8"))["brands"]:
                if len(b["name"]) > 3:
                    self.assertNotIn(b["name"], raw)
        for w in ("여성", "남성", "서울", "세\""):
            self.assertNotIn(w, raw)


class Helper(unittest.TestCase):
    """첫 화면 '고르기 도우미' — 화면의 규칙대로 골랐을 때 모든 분야에서 견줄 이름이 나오는지."""
    def setUp(self):
        self.js = (ROOT / "site/app.js").read_text(encoding="utf-8")
        self.page = (ROOT / "site/index.html").read_text(encoding="utf-8")

    def test_every_category_has_names_to_compare(self):
        most, fewest, ais = map(int, re.search(r"MOST = (\d), FEWEST = (\d), AIS = (\d)", self.js).groups())
        plain = lambda s: re.sub(r"[^0-9a-z가-힣]", "", s.lower())
        files = sorted((ROOT / "site/data/c").glob("*.json"))
        self.assertEqual(len(files), 24)
        for p in files:
            d, out = json.loads(p.read_text(encoding="utf-8")), []
            self.assertEqual(len(d["ais"]), 6)
            for b in sorted(d["brands"], key=lambda b: -sum(b["mentions"])):
                n = plain(b["name"])
                if len(out) < most and sum(m > 0 for m in b["mentions"]) >= ais and not any(n in o or o in n for o in out):
                    out.append(n)
            self.assertGreaterEqual(len(out), fewest, d["name"])

    def test_it_is_the_first_screen_and_never_says_recommended(self):
        self.assertLess(self.page.index('id="tab-help"'), self.page.index('id="tab-duel"'))
        self.assertLess(self.page.index('id="tab-duel"'), self.page.index('id="tab-quiz"'))
        self.assertIn('좋다는 평가가 아닙니다', self.js)
        for w in ("추천 후보", "추천 브랜드", "베스트", "최고의"):
            self.assertNotIn(w, self.js + self.page)

    def test_the_question_asks_for_sources_and_what_to_ask_the_shop(self):
        """2026-12-25 시험: 헬스장처럼 규정이 공개되지 않은 분야는 AI 에게 물어도 '모름' 이 절반을 넘었다."""
        body = self.js[self.js.index("function question("):self.js.index("const helpAddress")]
        for w in ("확인한 주소를 붙여 주세요", "짐작하지 말고 ‘모름’", "그 회사나 지점에 그대로 보낼 수 있는 질문 문장", "정부가 정한 기준"):
            self.assertIn(w, body)

    def test_the_message_for_the_gym_is_a_trial_with_neutral_questions(self):
        body = self.js[self.js.index("const visitText"):self.js.index("function visitCard")]
        lines = [x for x in re.findall(r'"([^"]*)"', body) if x not in (" ", "", "\\n")]
        self.assertEqual(len("".join(lines)) + 4, 196)               # 정한 문장 그대로
        self.assertFalse(re.search(r"\d{2,}|%|추천|피해|불법", "".join(lines)))
        self.assertIn('key === FIRST && new URLSearchParams(location.search).has("visit")', self.js)
        self.assertIn("(시범)", self.js)
        self.assertIn("추천한다는 뜻이 아닙니다", self.js)

    def test_what_the_visitor_types_stays_on_the_page(self):
        uses = [x for x in self.js.splitlines() if "help-wish" in x or re.search(r"\bwish\b", x)]
        self.assertTrue(uses)
        for x in uses:
            self.assertNotRegex(x, r"fetch|location|localStorage|address|innerHTML")


if __name__ == "__main__":
    unittest.main()
