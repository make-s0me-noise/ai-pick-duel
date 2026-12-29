"""GenRank.com 자료를 받아 site/data 에 작은 파일로 둔다. 화면은 이 파일만 읽는다.

한국 순위는 한 주에 한 번 바뀌므로 한 주에 한 번이면 된다 (분야마다 3번 + 2번).
새 자료를 모두 받은 뒤에만 옛 파일을 바꾼다. 도중에 멈추면 옛 화면이 그대로 남는다.
"""
import argparse
import html
import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import genrank

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "site" / "data"
BRANDS, WEEKS, SITES = 12, 12, 12
USUAL_AIS, COMMON_AIS, MOST, FEWEST = 6, 5, 4, 2      # 한국 순위는 AI 여섯 곳을 센다. 화면(app.js)은 다섯 곳 이상이 말한 이름을 넷까지 먼저 넣고, 둘은 있어야 견준다
KST = timezone(timedelta(hours=9))
AI_KO = {"Naver AI Briefing": "네이버 AI 브리핑", "Naver AI Tab": "네이버 AI 탭", "Google AI Overviews": "구글 AI 개요"}


def major(version) -> str:
    return str(version or "").split(".")[0]


def shape(matrix: dict, graph: dict, history: dict) -> dict:
    """API 답 세 개를 화면용 하나로 줄인다. 횟수는 그대로 옮기고 새로 계산하지 않는다."""
    ais = [i for i, s in enumerate(matrix["surfaces"]) if s["role"] == "scored"]
    rows = [r for r in matrix["rows"] if r["rank"] and not r.get("pinned")]
    at = {r["id"]: i for i, r in enumerate(rows)}
    pairs = {}
    for e in graph["edges"]:
        if e["a"] in at and e["b"] in at:
            i, j = sorted((at[e["a"]], at[e["b"]]))
            pairs[f"{i}-{j}"] = e["answers"]
    by = {}
    for link in graph["sources"]["links"]:
        if link["entity_id"] in at:
            by.setdefault(link["domain"], {})[at[link["entity_id"]]] = link["answers"]
    # 방법의 큰 번호가 다르면 순위를 견줄 수 없다 (공식 문서) → 지금과 같은 번호의 주만 쓴다
    weeks = history["weeks"]
    keep = [w["week_start"] for w in weeks if major(w["methodology_version"]) == major(weeks[-1]["methodology_version"])] if weeks else []
    ranks = {}
    for p in history["points"]:
        if p["entity_id"] in at and p["week_start"] in keep:
            ranks.setdefault(at[p["entity_id"]], [None] * len(keep))[keep.index(p["week_start"])] = p["rank"]
    c = matrix["category"]
    return {
        "key": c["key"], "name": c["name_ko"], "week": matrix["meta"]["week_start"], "window": [matrix["window"]["from_week"], matrix["window"]["to_week"]],
        "ais": [{"id": matrix["surfaces"][i]["model_id"], "name": AI_KO.get(matrix["surfaces"][i]["name"], matrix["surfaces"][i]["name"])} for i in ais],
        "trials": [rows[0]["cells"][i]["trials"] for i in ais] if rows else [],
        "brands": [{"slug": r["slug"], "name": r["name"], "rank": r["rank"], "mentions": [r["cells"][i]["mentions"] for i in ais]} for r in rows],
        "pairs": pairs,
        "sites": [{"domain": d["domain"], "by": by[d["domain"]]} for d in graph["sources"]["domains"] if d["domain"] in by],
        "weeks": keep, "ranks": ranks,
    }


def clear(a: int, b: int) -> bool:
    """차이가 뚜렷한가. 화면(app.js 의 duel)과 같은 기준"""
    return abs(a - b) > 1.5 * math.sqrt(a + b)


def board(files: dict) -> str:
    """분야마다 1위와 2위의 대결 한 줄. 스크립트 없이 읽어도 숫자가 보이게 index.html 에 글로 넣는다."""
    rows = []
    for k, d in files.items():
        x, y = d["brands"][:2]
        a, b = sum(x["mentions"]), sum(y["mentions"])
        link = "#" + "/".join(quote(s, safe="") for s in ("duel", k, x["slug"], y["slug"]))
        rows.append(f'<li><a href="{html.escape(link)}"><small>{html.escape(d["name"])}</small><b>{html.escape(x["name"])} {a}번</b> <span>대</span> '
                    f'<b>{html.escape(y["name"])} {b}번</b><small>{sum(d["trials"])}번 물음 · {"차이 뚜렷" if clear(a, b) else "비슷함"}</small></a></li>')
    week = next(iter(files.values()))["week"]
    return f'<p class="soft">{week} 주까지 4주 동안 AI들이 답에서 말한 횟수입니다. 순위는 GenRank.com이 무게를 달리해 더한 점수로 정해서, 2위의 횟수가 더 많은 분야도 있습니다. 누르면 AI마다의 차이와 참고한 사이트가 나옵니다.</p>\n<ul>\n' + "\n".join(rows) + "\n</ul>"


def fill(page: str, text: str) -> str:
    head, rest = page.split("<!-- 대결판 시작 -->")
    return head + "<!-- 대결판 시작 -->\n" + text + "\n<!-- 대결판 끝 -->" + rest.split("<!-- 대결판 끝 -->")[1]


def usable(d: dict) -> bool:
    return len(d["brands"]) >= 4 and len(d["ais"]) >= 3 and all(t > 0 for t in d["trials"])


def _plain(s: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]", "", s.lower())


def common(d: dict) -> list[str]:
    """화면이 처음에 넣어 줄 이름 (app.js 의 common 과 같은 규칙): 다섯 곳 이상이 한 번이라도 말한 것을 많이 나온 순서로, 이름이 겹치면 하나만."""
    out = []
    for b in sorted(d["brands"], key=lambda b: -sum(b["mentions"])):
        akin = any(_plain(o) in _plain(b["name"]) or _plain(b["name"]) in _plain(o) for o in out)
        if len(out) < MOST and sum(1 for n in b["mentions"] if n > 0) >= COMMON_AIS and not akin:
            out.append(b["name"])
    return out


def cautions(files: dict, dropped: list[str]) -> list[dict]:
    """갱신을 막지 않는 주의 (12-26 사장: 안 A — 후보가 모자라도 화면은 열고 까닭을 알린다, 받을 때는 기록만).
    화면은 이런 분야에서 처음 이름을 비우거나 하나만 넣고 직접 고르게 한다."""
    out = [{"key": k, "why": "자료가 적어 뺌"} for k in dropped]
    for k, d in files.items():
        if len(d["ais"]) < USUAL_AIS:
            out.append({"key": k, "why": f"AI {len(d['ais'])}곳만 집계됨 (보통 {USUAL_AIS}곳)"})
        if d["common"] < FEWEST:
            out.append({"key": k, "why": f"AI {COMMON_AIS}곳 이상이 말한 이름이 {d['common']}개 — 화면에서 직접 고르게 됨"})
    return out


class Fresh(Exception):
    """이미 그 주 자료를 갖고 있다 — 다시 받지 않는다 (실패가 아님)."""


def have_week(out: Path | None = None) -> str | None:
    try:
        return json.loads(((out or OUT) / "index.json").read_text(encoding="utf-8")).get("week")
    except (OSError, ValueError):
        return None


def measured(runs: list[dict]) -> str | None:
    """측정이 끝난 가장 새 주 (없으면 None). 한 주에 측정이 여럿 있다: 정기 측정과, 손으로 돌린 작은 측정.
    12-29: 손으로 돌린 3문항짜리가 실패해 목록 맨 위에 있자 맨 위 하나만 보고 '아직 안 끝남' 으로 알았다 (정기 2,939문항은 끝나 있었다).
    가장 새 주의 정기 측정이 하나라도 끝났고 아직 도는 정기 측정이 없으면 끝난 것으로 본다. 손으로 돌린 것은 세지 않는다."""
    if not runs:
        return None
    week = max(r["week_start"] for r in runs)
    mine = [r["status"] for r in runs if r["week_start"] == week and r.get("trigger_type", "scheduled") == "scheduled"]
    done = "completed" in mine and all(x in ("completed", "failed") for x in mine)
    return week if done else None


def collect(client, keys: list[str], say=print, have: str | None = None, now: datetime | None = None) -> tuple[dict, dict]:
    """have = 지금 갖고 있는 자료의 주. 측정이 끝난 가장 새 주가 그것과 같으면 한 번만 묻고 멈춘다 —
    월요일에 측정이 안 끝났을 때를 대비해 화 · 수에도 예약을 돌리되, 이미 받았으면 72번을 다시 부르지 않게 (12-29)."""
    week = measured(client.get("/runs", weeks=2)["runs"])
    if not week:
        raise genrank.Stop("이번 주 측정이 아직 끝나지 않았습니다. 다음에 다시 받습니다")
    if have and week == have:
        raise Fresh(f"{have} 주 자료를 이미 갖고 있습니다. 다시 받지 않습니다")
    files = {}
    for k in keys:
        d = shape(client.get(f"/categories/{k}/matrix", limit=BRANDS), client.get(f"/categories/{k}/graph", nodes=BRANDS + 5, min_answers=1, domains=SITES),
                  client.get(f"/categories/{k}/history", weeks=WEEKS, top=BRANDS))
        if usable(d):
            d["common"] = len(common(d))                 # 화면이 처음에 넣어 줄 이름 수 (0 · 1 이면 화면이 직접 고르게 한다)
            files[k] = d
        say(f"{k} {'받음' if k in files else '자료가 적어 뺌'}")
    if len(files) < len(keys) * 0.8:
        raise genrank.Stop(f"받은 분야가 너무 적습니다 ({len(files)}/{len(keys)})")
    first = next(iter(files.values()))
    index = {"source": "GenRank.com", "week": first["week"], "window": first["window"],
             "categories": [{"key": k, "name": d["name"]} for k, d in files.items()],
             "fetched": (now or datetime.now(KST)).astimezone(KST).isoformat(timespec="minutes"),      # 받은 때 — 월요일에 이 날짜가 지난주면 갱신이 안 된 것
             "cautions": cautions(files, [k for k in keys if k not in files])}
    return index, files


def save(index: dict, files: dict, out: Path = OUT) -> None:
    (out / "c").mkdir(parents=True, exist_ok=True)
    dump = lambda p, d: p.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for k, d in files.items():
        dump(out / "c" / f"{k}.json", d)
    dump(out / "index.json", index)                    # 목록을 마지막에 바꿔야 없는 파일을 가리키지 않는다
    page = out.parent / "index.html"
    page.write_text(fill(page.read_text(encoding="utf-8"), board(files)), encoding="utf-8", newline="\n")


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--gap", type=float, default=genrank.GAP, help="부르는 간격(초)")
    a = p.parse_args(argv)
    try:
        c = genrank.Client(genrank.key(), gap=max(2.1, a.gap))
        index, files = collect(c, json.loads((ROOT / "categories.json").read_text(encoding="utf-8")), have=have_week())
    except Fresh as e:
        print("그대로 둠:", e)
        return 0
    except genrank.Stop as e:
        print("멈춤:", e, file=sys.stderr)
        return 1
    save(index, files)
    for w in index["cautions"]:                         # 막지 않는다. 실행 기록과 index.json 에만 남긴다
        print(f"주의: {w['key']} — {w['why']}")
    print(f"분야 {len(files)}개 · 주의 {len(index['cautions'])}건 · 부른 횟수 {c.calls} · 남은 횟수 하루 {c.left.get('day')} 한 달 {c.left.get('month')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
