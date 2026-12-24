"""GenRank.com 자료를 받아 site/data 에 작은 파일로 둔다. 화면은 이 파일만 읽는다.

한국 순위는 한 주에 한 번 바뀌므로 한 주에 한 번이면 된다 (분야마다 3번 + 2번).
새 자료를 모두 받은 뒤에만 옛 파일을 바꾼다. 도중에 멈추면 옛 화면이 그대로 남는다.
"""
import argparse
import json
import sys
from pathlib import Path

import genrank

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "site" / "data"
BRANDS, WEEKS, SITES = 12, 12, 12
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


def usable(d: dict) -> bool:
    return len(d["brands"]) >= 4 and len(d["ais"]) >= 3 and all(t > 0 for t in d["trials"])


def collect(client, keys: list[str], say=print) -> tuple[dict, dict]:
    run = client.get("/runs", weeks=2)["runs"]
    if not run or run[0]["status"] != "completed":
        raise genrank.Stop("이번 주 측정이 아직 끝나지 않았습니다. 다음에 다시 받습니다")
    files = {}
    for k in keys:
        d = shape(client.get(f"/categories/{k}/matrix", limit=BRANDS), client.get(f"/categories/{k}/graph", nodes=BRANDS + 5, min_answers=1, domains=SITES),
                  client.get(f"/categories/{k}/history", weeks=WEEKS, top=BRANDS))
        if usable(d):
            files[k] = d
        say(f"{k} {'받음' if k in files else '자료가 적어 뺌'}")
    if len(files) < len(keys) * 0.8:
        raise genrank.Stop(f"받은 분야가 너무 적습니다 ({len(files)}/{len(keys)})")
    first = next(iter(files.values()))
    index = {"source": "GenRank.com", "week": first["week"], "window": first["window"],
             "categories": [{"key": k, "name": d["name"]} for k, d in files.items()]}
    return index, files


def save(index: dict, files: dict, out: Path = OUT) -> None:
    (out / "c").mkdir(parents=True, exist_ok=True)
    dump = lambda p, d: p.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for k, d in files.items():
        dump(out / "c" / f"{k}.json", d)
    dump(out / "index.json", index)                    # 목록을 마지막에 바꿔야 없는 파일을 가리키지 않는다


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--gap", type=float, default=genrank.GAP, help="부르는 간격(초)")
    a = p.parse_args(argv)
    try:
        c = genrank.Client(genrank.key(), gap=max(2.1, a.gap))
        index, files = collect(c, json.loads((ROOT / "categories.json").read_text(encoding="utf-8")))
    except genrank.Stop as e:
        print("멈춤:", e, file=sys.stderr)
        return 1
    save(index, files)
    print(f"분야 {len(files)}개 · 부른 횟수 {c.calls} · 남은 횟수 하루 {c.left.get('day')} 한 달 {c.left.get('month')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
