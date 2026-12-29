import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fetch_data
import genrank

SURF = [{"model_id": "a/1", "name": "Naver AI Briefing", "role": "scored"}, {"model_id": "b/2", "name": "GPT", "role": "scored"},
        {"model_id": "c/3", "name": "Old", "role": "observed"}, {"model_id": "d/4", "name": "Gemini", "role": "scored"}]


def matrix(n=5):
    rows = [{"id": f"id{i}", "slug": f"s{i}", "name": f"브랜드{i}", "rank": i + 1, "cells": [{"model_id": s["model_id"], "trials": 32, "mentions": 10 - i + k} for k, s in enumerate(SURF)]} for i in range(n)]
    return {"meta": {"week_start": "2026-12-20"}, "category": {"key": "k", "name_ko": "카페"}, "window": {"from_week": "2026-11-29", "to_week": "2026-12-20"}, "surfaces": SURF, "rows": rows}


GRAPH = {"edges": [{"a": "id2", "b": "id0", "answers": 7}, {"a": "id0", "b": "없는것", "answers": 9}],
         "sources": {"domains": [{"domain": "x.com"}, {"domain": "y.com"}], "links": [{"domain": "x.com", "entity_id": "id1", "answers": 3}, {"domain": "y.com", "entity_id": "없는것", "answers": 5}]}}
HISTORY = {"weeks": [{"week_start": "w1", "methodology_version": "4.3"}, {"week_start": "w2", "methodology_version": "7.0"}, {"week_start": "w3", "methodology_version": "7.2"}],
           "points": [{"week_start": "w1", "entity_id": "id0", "rank": 9}, {"week_start": "w2", "entity_id": "id0", "rank": 2}, {"week_start": "w3", "entity_id": "id0", "rank": 1}, {"week_start": "w3", "entity_id": "id1", "rank": 2}]}


class Fake:
    def __init__(self, status="completed", rows=5, runs=None):
        self.status, self.rows, self.paths, self.runs = status, rows, [], runs

    def get(self, path, **q):
        self.paths.append(path)
        if path == "/runs":
            return {"runs": self.runs or [{"week_start": "2026-12-20", "status": self.status}]}
        return matrix(self.rows) if path.endswith("matrix") else GRAPH if path.endswith("graph") else HISTORY


class Shape(unittest.TestCase):
    def test_counts_are_copied_and_only_scored_ais_are_used(self):
        d = fetch_data.shape(matrix(), GRAPH, HISTORY)
        self.assertEqual([a["name"] for a in d["ais"]], ["네이버 AI 브리핑", "GPT", "Gemini"])
        self.assertEqual((d["trials"], d["brands"][1]["mentions"]), ([32, 32, 32], [9, 10, 12]))
        self.assertEqual((d["pairs"], d["sites"]), ({"0-2": 7}, [{"domain": "x.com", "by": {1: 3}}]))

    def test_ranks_from_another_method_are_not_compared(self):
        d = fetch_data.shape(matrix(), GRAPH, HISTORY)
        self.assertEqual((d["weeks"], d["ranks"]), (["w2", "w3"], {0: [2, 1], 1: [None, 2]}))


class Collect(unittest.TestCase):
    def test_waits_until_the_week_is_finished(self):
        f = Fake("running")
        with self.assertRaises(genrank.Stop):
            fetch_data.collect(f, ["k"], lambda s: None)
        self.assertEqual(f.paths, ["/runs"])

    def test_a_week_we_already_have_is_asked_once_and_left_alone(self):
        f = Fake()
        with self.assertRaises(fetch_data.Fresh):
            fetch_data.collect(f, ["k"], lambda s: None, have="2026-12-20")
        self.assertEqual(f.paths, ["/runs"])                                  # 한 번만 묻는다
        g = Fake()
        index, files = fetch_data.collect(g, ["k"], lambda s: None, have="2026-12-13")   # 새 주면 받는다
        self.assertEqual((len(g.paths), list(files)), (4, ["k"]))
        with self.assertRaises(genrank.Stop):                                 # 측정이 안 끝났으면 갖고 있는 주와 상관없이 기다린다
            fetch_data.collect(Fake("running"), ["k"], lambda s: None, have="2026-12-13")

    def test_a_failed_side_run_does_not_hide_a_finished_week(self):
        """12-29 실제 응답: 정기 측정은 끝났는데 손으로 돌린 3문항짜리가 실패해 맨 위에 있었다."""
        run = lambda week, status, how="scheduled": {"week_start": week, "status": status, "trigger_type": how}
        real = [run("2026-12-27", "failed", "manual"), run("2026-12-27", "completed"), run("2026-12-27", "completed"), run("2026-12-20", "completed")]
        self.assertEqual(fetch_data.measured(real), "2026-12-27")
        f = Fake(runs=real)
        fetch_data.collect(f, ["k"], lambda s: None, have="2026-12-20")
        self.assertEqual(len(f.paths), 4)                                     # 새 주로 보고 받는다
        with self.assertRaises(fetch_data.Fresh):
            fetch_data.collect(Fake(runs=real), ["k"], lambda s: None, have="2026-12-27")
        for runs in ([], [run("2026-12-27", "running"), run("2026-12-27", "completed"), run("2026-12-20", "completed")],   # 정기 측정이 아직 돈다
                     [run("2026-12-27", "failed"), run("2026-12-20", "completed")],                                          # 새 주의 정기 측정이 끝난 적 없다
                     [run("2026-12-27", "completed", "manual"), run("2026-12-20", "completed")]):                            # 손으로 돌린 것만 끝났다
            self.assertIsNone(fetch_data.measured(runs))

    def test_the_week_we_have_is_read_from_the_site_data(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(fetch_data.have_week(Path(d)))
            (Path(d) / "index.json").write_text('{"week": "2026-12-20"}', encoding="utf-8")
            self.assertEqual(fetch_data.have_week(Path(d)), "2026-12-20")
            (Path(d) / "index.json").write_text("{", encoding="utf-8")
            self.assertIsNone(fetch_data.have_week(Path(d)))

    def test_too_little_data_keeps_the_old_site(self):
        with self.assertRaises(genrank.Stop):
            fetch_data.collect(Fake(rows=2), ["k"], lambda s: None)

    def test_three_calls_for_each_category(self):
        f = Fake()
        index, files = fetch_data.collect(f, ["k", "k2"], lambda s: None)
        self.assertEqual((len(f.paths), index["categories"]), (7, [{"key": "k", "name": "카페"}, {"key": "k2", "name": "카페"}]))
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "index.html").write_text("앞<!-- 대결판 시작 -->옛것<!-- 대결판 끝 -->뒤", encoding="utf-8")
            for _ in range(2):                         # 두 번 받아도 한 벌만 있어야 한다
                fetch_data.save(index, files, Path(t) / "data")
            page = (Path(t) / "index.html").read_text(encoding="utf-8")
            self.assertEqual((page[0], page[-1], page.count("<li>"), "옛것" in page), ("앞", "뒤", 2, False))
            self.assertIn("브랜드0 34번", page)
            self.assertEqual(json.loads((Path(t) / "data" / "c" / "k.json").read_text(encoding="utf-8"))["name"], "카페")


class Cautions(unittest.TestCase):
    """12-26 사장: 처음에 넣어 줄 이름이 모자라도 화면은 열고 까닭을 알린다 (안 A). 받을 때는 막지 않고 기록만 한다."""
    @staticmethod
    def cat(ais, brands):
        return {"ais": [{}] * ais, "brands": [{"name": n, "mentions": m} for n, m in brands]}

    def test_the_first_names_follow_the_same_rule_as_the_page(self):
        d = self.cat(6, [("가", [5, 4, 3, 2, 1, 0]), ("나", [9, 9, 0, 0, 9, 9]), ("하기스", [3, 3, 3, 3, 3, 3]), ("하기스 네이처메이드", [2, 2, 2, 2, 2, 2]),
                         ("다", [1, 1, 1, 1, 1, 1]), ("라", [1, 1, 1, 1, 1, 0]), ("마", [1, 1, 1, 1, 0, 1])])
        self.assertEqual(fetch_data.common(d), ["하기스", "가", "다", "라"])      # 네 곳만 말한 '나' 와 이름이 겹치는 것은 빠지고, 넷까지만
        js = (Path(__file__).resolve().parents[1] / "site" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const MOST = 4, FEWEST = 2, AIS = 5, USUAL = 6,", js)
        self.assertEqual((fetch_data.MOST, fetch_data.FEWEST, fetch_data.COMMON_AIS, fetch_data.USUAL_AIS), (4, 2, 5, 6))
        self.assertIn("out.length < MOST && spoke(b) >= AIS && !out.some((o) => akin(o.name, b.name))", js)

    def test_thin_categories_are_noted_but_not_blocked(self):
        ok = self.cat(6, [("가", [1] * 6), ("나", [1] * 6)])
        five = self.cat(5, [("가", [1] * 5), ("나", [1] * 5)])
        split = self.cat(6, [("가", [1] * 6), ("나", [1, 1, 1, 1, 0, 0])])
        for d in (ok, five, split):
            d["common"] = len(fetch_data.common(d))
        notes = fetch_data.cautions({"ok": ok, "five": five, "split": split}, ["gone"])
        self.assertEqual([(n["key"], n["why"][:9]) for n in notes], [("gone", "자료가 적어 뺌"), ("five", "AI 5곳만 집계"), ("split", "AI 5곳 이상이")])
        self.assertIn("1개", notes[2]["why"])

    def test_the_index_says_when_it_was_fetched_and_what_to_watch(self):
        from datetime import datetime, timezone
        index, files = fetch_data.collect(Fake(), ["k"], lambda s: None, now=datetime(2026, 12, 28, 0, 17, tzinfo=timezone.utc))
        self.assertEqual(index["fetched"], "2026-12-28T09:17+09:00")              # 한국 시각으로 적는다
        self.assertEqual(files["k"]["common"], 0)                                 # 시험 자료는 AI 세 곳뿐 — 다섯 곳 기준을 채울 수 없다
        self.assertEqual([n["key"] for n in index["cautions"]], ["k", "k"])
        self.assertEqual(index["categories"], [{"key": "k", "name": "카페"}])     # 목록의 모양은 그대로 (화면 · 검사가 읽는다)

    def test_the_page_does_not_read_a_missing_name(self):
        """12-26 모의 시험: 처음 이름이 0 · 1개면 questionCard 가 없는 이름의 slug 를 읽다 멈췄다."""
        js = (Path(__file__).resolve().parents[1] / "site" / "app.js").read_text(encoding="utf-8")
        card = js.split("function questionCard(d, picks, c) {")[1].split("\nfunction ")[0]
        self.assertLess(card.index("if (picks.length < FEWEST) {"), card.index("picks[0].slug"))      # 둘이 안 되면 먼저 돌아간다
        self.assertIn('x.setAttribute("aria-disabled", "true")', card)
        self.assertIn("function shortage(d, k)", js)

    def test_the_first_screen_compares_the_ais_then_shows_where_the_answers_came_from(self):
        """12-29 사장: AI 6곳의 답 비교 → 답이 참고한 곳 → 물어볼 질문을 한 화면으로 잇는다. 맞혀 보기는 뺀다."""
        root = Path(__file__).resolve().parents[1]
        js, page = (root / "site" / "app.js").read_text(encoding="utf-8"), (root / "site" / "index.html").read_text(encoding="utf-8")
        show = js.split("async function showHelp(key, slugs) {")[1].split("\n}\n")[0]
        self.assertIn('$("look").replaceChildren(firstsCard(d), sitesCard(d));', show)
        for before, after in (('id="split"', 'id="look"'), ('id="look"', 'id="help-wish"'), ('id="help-wish"', 'id="helper"')):
            self.assertLess(page.index(before), page.index(after))
        for gone in ('id="tab-quiz"', 'id="quiz"'):
            self.assertNotIn(gone, page)
        for gone in ("renderQuiz", "newGame", "ROUNDS"):
            self.assertNotIn(gone, js)
        card = js.split("function firstsCard(d) {")[1].split("\n}\n")[0]
        self.assertIn("address(d.key, x.lead.slug, x.rival.slug)", card)                            # 대결 화면으로 가는 링크
        self.assertIn("좋다는 평가가 아닙니다", card)
        # 한 AI 안에서 가장 많은 횟수가 여러 이름에 같으면 어느 쪽으로도 세지 않는다
        self.assertIn("t.length === 1 && t[0] === b", js.split("function firsts(d) {")[1].split("\n}\n")[0])
        sites = js.split("function sitesCard(d) {")[1].split("\n}\n")[0]
        self.assertIn("한 답이 여러 이름을 말하면 겹쳐 세고", sites)                                  # 더한 수라는 것을 늘 적는다
        self.assertIn("광고나 협찬 글이 섞여 있을 수 있으니", sites)

    def test_every_category_has_answers_and_sites_to_show(self):
        files = sorted((Path(__file__).resolve().parents[1] / "site" / "data" / "c").glob("*.json"))
        self.assertEqual(len(files), 24)
        for p in files:
            d = json.loads(p.read_text(encoding="utf-8"))
            said = sum(1 for k in range(len(d["ais"])) if max(b["mentions"][k] for b in d["brands"]) > 0)
            self.assertGreaterEqual(said, 2, d["name"])                                             # 견줄 AI 가 둘 이상
            self.assertTrue(d["sites"] and all(isinstance(n, int) and n > 0 for x in d["sites"] for n in x["by"].values()), d["name"])


class Call(unittest.TestCase):
    def client(self, opener):
        self.slept = []
        return genrank.Client("grk_secret", 6.5, opener, self.slept.append, lambda: 0.0)

    def test_refused_call_stops_without_retry_and_never_shows_the_key(self):
        n = []

        def refuse(req, timeout):
            n.append(req.full_url)
            raise urllib.error.HTTPError(req.full_url, 429, "x", {}, io.BytesIO(b'{"code":"QUOTA_EXCEEDED"}'))
        with self.assertRaises(genrank.Stop) as e:
            self.client(refuse).get("/runs")
        self.assertEqual(len(n), 1)
        self.assertNotIn("grk_secret", str(e.exception) + n[0])
        self.assertIn("QUOTA_EXCEEDED", str(e.exception))

    def test_a_broken_connection_is_tried_once_more(self):
        class R(io.BytesIO):
            headers = {}
        for fails, ok in ((1, True), (2, False)):
            n = []

            def flaky(req, timeout):
                n.append(1)
                if len(n) <= fails:
                    raise TimeoutError
                return R(b'{"a":1}')
            if ok:
                self.assertEqual(self.client(flaky).get("/x"), {"a": 1})
            else:
                with self.assertRaises(genrank.Stop):
                    self.client(flaky).get("/x")
            self.assertEqual(len(n), 2)

    def test_keeps_the_gap_between_calls(self):
        class R(io.BytesIO):
            headers = {}
        c = self.client(lambda req, timeout: R(b"{}"))
        c.get("/a"), c.get("/b")
        self.assertEqual(self.slept, [6.5])


class Board(unittest.TestCase):
    def test_names_cannot_become_tags(self):
        d = fetch_data.shape(matrix(), GRAPH, HISTORY)
        d["brands"][0]["name"] = "<b>나쁜 이름</b>"
        self.assertNotIn("<b>나쁜", fetch_data.board({"k": d}))

    def test_same_rule_as_the_page(self):
        js = (Path(__file__).resolve().parents[1] / "site" / "app.js").read_text(encoding="utf-8")
        self.assertIn("Math.abs(A - B) > 1.5 * Math.sqrt(A + B)", js)
        self.assertEqual((fetch_data.clear(57, 52), fetch_data.clear(74, 44)), (False, True))


class Files(unittest.TestCase):
    def test_no_key_in_anything_that_is_published(self):
        root = Path(__file__).resolve().parents[1]
        for p in root.rglob("*"):
            if p.is_file() and not {".git", "local", "__pycache__", ".env"} & set(p.relative_to(root).parts):
                self.assertNotRegex(p.read_text(encoding="utf-8", errors="ignore"), r"grk_(?!secret)[A-Za-z0-9]{8,}", p.name)


if __name__ == "__main__":
    unittest.main()
