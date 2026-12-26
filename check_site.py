"""올리기 전 검사: 저장소의 자료가 빠짐없고 한 주로 맞는지, 지금 공개된 화면보다 옛것이 아닌지.

python check_site.py                 저장소 자료만
python check_site.py <index.json 주소>  공개된 화면의 주와도 비교
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parent / "site" / "data"
WEEK = re.compile(r"20\d\d-\d\d-\d\d")


def problems(data: Path = DATA) -> tuple[str, list[str]]:
    """(자료의 주, 문제 목록)"""
    index = json.loads((data / "index.json").read_text(encoding="utf-8"))
    week, bad = str(index.get("week") or ""), []
    if not WEEK.fullmatch(week):
        bad.append(f"주가 날짜가 아님: {week}")
    if not index.get("categories"):
        bad.append("분야가 없음")
    for c in index.get("categories") or []:
        try:
            d = json.loads((data / "c" / f"{c['key']}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            bad.append(f"{c['key']} 자료를 읽지 못함")
            continue
        if d["week"] != week:
            bad.append(f"{c['key']} 의 주가 다름: {d['week']}")
    if week and week not in (data.parent / "index.html").read_text(encoding="utf-8"):
        bad.append("첫 화면 대결판의 주가 다름")
    return week, bad


def public_week(url: str, tries: int = 3, wait: float = 5, opener=urllib.request.urlopen) -> str:
    """공개된 화면의 주. 아직 공개한 적이 없으면(404) 빈 글, 그 밖에 읽지 못하면 오류."""
    for n in range(tries):
        try:
            with opener(f"{url}?t={int(time.time())}", timeout=20) as r:
                week = str(json.loads(r.read().decode("utf-8")).get("week") or "")
            if WEEK.fullmatch(week):
                return week
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return ""
        except (OSError, ValueError):
            pass
        if n + 1 < tries:
            time.sleep(wait)
    raise RuntimeError("공개된 화면의 주를 읽지 못함")


def main(argv=None, read=public_week) -> int:
    args = sys.argv[1:] if argv is None else argv
    week, bad = problems()
    if args and not bad:
        try:
            now = read(args[0])
        except RuntimeError as e:
            bad.append(str(e))
        else:
            if now > week:
                bad.append(f"공개된 화면({now})보다 옛 자료({week})")
    for b in bad:
        print("멈춤:", b, file=sys.stderr)
    print(f"{week} 주 자료 · 문제 {len(bad)}개")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
