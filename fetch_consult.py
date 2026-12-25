"""공정거래위원회 '1372 소비자상담 상담상세현황' (공공데이터포털)에서 분야마다 상담 까닭을 세어 화면용 파일 하나로 만든다.

사용: python fetch_consult.py 202609 202611      (첫 달, 끝 달)
상담마다 품목 이름과 상담 까닭만 세고 성별 · 나이 · 지역은 읽지도 남기지도 않는다. 회사 이름은 원래 자료에 없다.
GenRank.com 자료와는 섞지 않는다: 상담은 품목 이야기이고 어느 브랜드의 이야기인지 알 수 없다.
"""
import html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "site" / "data" / "consult.json"
API = "https://apis.data.go.kr/1130000/CcnDscsnDetailSttus_2Service/getDscsnDetailSttus_2"
PAGE = "https://www.data.go.kr/data/15127091/openapi.do"
SIZE, GAP = 5000, 0.4
LEAST = 30          # 석 달 상담이 이보다 적은 분야는 보여 주지 않는다 (자료를 받기 전에 정함)
FEW = 100           # 이보다 적으면 '적어서 참고만' 이라고 적는다
SKIP = "단순문의.상담"   # 무엇을 물었는지 알 수 없어 순서에서 뺀다. 비율의 분모에는 넣는다
NAMES = {"품질(물품/용역)": "품질", "계약해제.해지/위약금": "계약 해제 · 해지, 위약금", "계약불이행(불완전이행)": "계약 불이행",
         "청약철회": "청약 철회", "부당행위": "부당 행위", "AS불만": "AS 불만", "가격.요금": "가격 · 요금"}
# 까닭마다 고르기 전에 볼 것. 상담 자료가 아니라 이 화면이 쓴 말이다
CHECK = {
    "외식": {"품질": "음식이 이상하면 치우기 전에 사진을 남기고 바로 말하기", "계약 해제 · 해지, 위약금": "예약금이 있으면 언제까지 취소해야 돌려받는지 보기",
           "부당 행위": "이용권이나 쿠폰은 쓸 수 있는 매장과 날짜를 먼저 보기"},
    "먹는 것": {"품질": "받자마자 소비기한과 포장을 보고, 이상하면 먹기 전에 사진 남기기", "계약 불이행": "보내 주는 날과, 상하거나 빠졌을 때 어떻게 해 주는지 보기",
              "청약 철회": "먹는 것도 돌려보낼 수 있는지, 배송비는 누가 내는지 보기", "가격 · 요금": "표시된 값과 실제로 결제되는 값이 같은지 보기", "부당 행위": "행사 조건과 환불 기준을 화면으로 남겨 두기"},
    "입는 것": {"품질": "입기 전에 바느질과 색을 살피고, 이상하면 꼬리표를 떼지 않기", "청약 철회": "돌려보낼 수 있는 날짜와 반품 배송비를 먼저 보기", "계약 불이행": "보내 주는 날과, 늦어질 때 취소할 수 있는지 보기"},
    "가방": {"품질": "받자마자 바퀴, 손잡이, 잠금장치를 움직여 보기", "계약 불이행": "보내 주는 날이 여행 날보다 넉넉히 빠른지 보기", "청약 철회": "돌려보낼 수 있는 날짜와 반품 배송비를 먼저 보기"},
    "가구": {"품질": "설치하는 자리에서 흠, 흔들림, 냄새를 살피고 사진 남기기", "청약 철회": "뜯거나 설치한 뒤에도 돌려보낼 수 있는지, 가져가는 값은 얼마인지 보기",
           "계약 해제 · 해지, 위약금": "주문 제작이면 언제부터 취소가 안 되고 얼마를 빼는지 보기", "계약 불이행": "보내 주는 날과 설치까지 해 주는지를 글로 받아 두기"},
    "가전": {"품질": "설치한 날 바로 켜 보고, 이상하면 영상으로 남기기", "AS 불만": "무상 수리 기간과 수리를 맡기는 곳을 먼저 보기", "계약 불이행": "보내 주는 날과 설치에 더 드는 돈이 있는지 보기",
           "계약 해제 · 해지, 위약금": "주문을 취소할 수 있는 때와 그때 빠지는 돈 보기"},
    "아기용품": {"품질": "새 묶음을 뜯으면 냄새와 이물질부터 살피기", "계약 해제 · 해지, 위약금": "정기 배송이면 언제든 멈출 수 있는지 보기", "청약 철회": "한 묶음만 뜯어도 나머지를 돌려보낼 수 있는지 보기"},
    "통신": {"계약 해제 · 해지, 위약금": "약정 기간과 중간에 바꿀 때 내는 돈 보기", "계약 불이행": "약속받은 할인과 사은품을 계약서에 글로 남기기", "부당 행위": "가입할 때 들은 말과 계약서가 같은지 한 줄씩 보기"},
    "택배": {"계약 불이행": "운송장에 물건 이름과 값을 적고, 포장한 모습을 사진으로 남기기", "품질": "받은 자리에서 상자를 살피고, 부서졌으면 바로 사진 남기기", "부당 행위": "문 앞에 두어도 되는지 미리 정해 적어 두기"},
    "중고차": {"품질": "성능 · 상태 점검 기록과 실제 차를 함께 보고 직접 몰아 보기", "계약 불이행": "말로 들은 수리와 보증 조건을 계약서에 적어 두기", "계약 해제 · 해지, 위약금": "계약금을 보내기 전에, 취소하면 돌려받는지 보기"},
    "다니는 곳": {"계약 해제 · 해지, 위약금": "중간에 그만두면 얼마를 돌려받는지, 할인 전 값으로 빼는지 보기", "계약 불이행": "수업 횟수, 시간, 선생님이 바뀔 때의 약속을 글로 받아 두기", "청약 철회": "결제한 뒤 며칠 안에 취소할 수 있는지 보기"},
    "중개": {"계약 해제 · 해지, 위약금": "계약금을 보내기 전에, 깨지면 중개 보수를 내는지 묻기", "계약 불이행": "말로 들은 집 상태와 조건을 계약서에 적어 두기", "부당 행위": "중개 보수가 얼마인지 계약하기 전에 글로 받기"},
}


class Stop(Exception):
    pass


def key() -> str:
    k = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not k and (ROOT / ".env").exists():
        m = re.search(r"^DATA_GO_KR_KEY=(.*)$", (ROOT / ".env").read_text(encoding="utf-8-sig"), re.M)
        k = m.group(1).strip().strip('"') if m else ""
    if not k:
        raise Stop("DATA_GO_KR_KEY 가 없습니다")
    return urllib.parse.unquote(k)          # 두 가지 인증키 어느 쪽을 넣어도 된다


def rows(body: str) -> tuple[int, list]:
    try:
        d = json.loads(body)
        d = d.get("response", d)
        b, code = d.get("body", d), str((d.get("header") or d).get("resultCode", ""))
        items = b.get("items") or []
        if isinstance(items, dict):
            items = items.get("item") or []
        total = int(b["totalCount"])
    except (ValueError, KeyError, TypeError, AttributeError):
        raise Stop("자료가 아닌 답이 왔습니다") from None
    if code not in ("00", "0"):
        raise Stop(f"오류 답 {code}")
    return total, [items] if isinstance(items, dict) else items


def ask(k: str, month: str, page: int) -> str:
    q = urllib.parse.urlencode({"serviceKey": k, "pageNo": page, "numOfRows": SIZE, "resultType": "json", "rcptYm": month})
    try:
        with urllib.request.urlopen(f"{API}?{q}", timeout=90) as r:
            return r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        raise Stop(f"HTTP {e.code}") from None          # 주소에 키가 들어 있어 원래 오류를 이어 붙이지 않는다
    except OSError as e:
        raise Stop(f"연결 실패 ({type(e).__name__})") from None


def month(name: str, get, wait=time.sleep) -> Counter:
    """한 달을 끝까지 받아 (품목, 까닭)별로 센다. 전체 건수와 다르면 쓰지 않는다."""
    out, got, page, total = Counter(), 0, 1, None
    while total is None or got < total:
        n, items = rows(get(name, page))
        total = n if total is None else total
        if n != total or not items:
            raise Stop(f"{name} 건수가 맞지 않습니다")
        for x in items:
            if x.get("rcptYm") != name:
                raise Stop(f"{name} 에 다른 달이 섞였습니다")
            out[((x.get("prdlstSclasNm") or "").strip(), (x.get("dscsnCnClNm") or "").strip())] += 1
        got, page = got + len(items), page + 1
        wait(GAP)
    if got != total:
        raise Stop(f"{name} 건수가 맞지 않습니다")
    return out


def months(a: str, b: str) -> list[str]:
    y, m, out = int(a[:4]), int(a[4:]), []
    while f"{y}{m:02d}" <= b:
        out.append(f"{y}{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def shape(count: Counter, names: dict, table: dict, span: list[str]) -> dict:
    every = Counter()
    for (_, why), n in count.items():
        if why:
            every[why] += n
    total, cats = sum(every.values()), {}
    for k, t in table.items():
        c = Counter()
        for (item, why), n in count.items():
            if item in t["items"] and why:
                c[why] += n
        n = sum(c.values())
        if k not in names or n < LEAST:
            continue
        top = sorted((w for w in c if w != SKIP), key=lambda w: (-c[w], w))[:3]
        cats[k] = {"name": names[k], "items": t["items"], "n": n, "few": n < FEW,
                   "top": [{"why": NAMES[w], "n": c[w], "pct": int(c[w] * 100 / n + 0.5), "all": int(every[w] * 100 / total + 0.5), "check": CHECK[t["group"]][NAMES[w]]} for w in top]}
    return {"source": "공정거래위원회 1372 소비자상담 상담상세현황 서비스 (공공데이터포털)", "url": PAGE, "months": span, "total": total, "categories": cats}


def when(d: dict) -> str:
    a, b = d["months"][0], d["months"][-1]
    return f"{a[:4]}년 {int(a[4:])}월부터 " + (f"{b[:4]}년 " if a[:4] != b[:4] else "") + f"{int(b[4:])}월까지"


def section(d: dict) -> str:
    """첫 화면에 글로 넣는 목록. 스크립트 없이도 열어 볼 수 있다."""
    e, out = html.escape, []
    for c in sorted(d["categories"].values(), key=lambda c: -c["top"][0]["pct"]):
        t = c["top"]
        lines = "".join(f'<li><b>{e(x["why"])} {x["pct"]}%</b> <span>모든 품목은 {x["all"]}%</span><br>{e(x["check"])}</li>' for x in t)
        out.append(f'<li><details><summary><span><b>{e(c["name"])}</b> {e(t[0]["why"])} {t[0]["pct"]}%</span></summary><ol>{lines}</ol>'
                   f'<p class="soft">상담 {c["n"]:,}건 · 센 품목: {e(", ".join(c["items"]))}{" · 상담이 적어 참고만 하세요" if c["few"] else ""}</p></details></li>')
    return (f'<p class="soft">{when(d)} 전국 소비자상담 {d["total"]:,}건에서 품목마다 가장 많이 상담한 까닭입니다. 단순 문의는 순서에서 뺐습니다. 회사 이름은 자료에 없어, 위 브랜드에 대한 상담이 아닙니다.</p>\n<ul>\n'
            + "\n".join(out) + f'\n</ul>\n<p class="soft">자료: <a href="{PAGE}">{e(d["source"])}</a>. 확인할 것은 이 화면이 쓴 말입니다.</p>')


def fill(page: str, text: str) -> str:
    head, rest = page.split("<!-- 상담 시작 -->")
    return head + "<!-- 상담 시작 -->\n" + text + "\n<!-- 상담 끝 -->" + rest.split("<!-- 상담 끝 -->")[1]


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    if len(a) != 2 or not all(re.fullmatch(r"20\d\d(0[1-9]|1[0-2])", x) for x in a) or a[0] > a[1]:
        print("사용: python fetch_consult.py 202609 202611", file=sys.stderr)
        return 2
    try:
        k, span, count = key(), months(*a), Counter()
        for m in span:
            count += month(m, lambda name, page: ask(k, name, page))
            print(m, "받음")
    except Stop as e:
        print("멈춤:", e, file=sys.stderr)
        return 1
    names = {c["key"]: c["name"] for c in json.loads((ROOT / "site/data/index.json").read_text(encoding="utf-8"))["categories"]}
    d = shape(count, names, json.loads((ROOT / "consult_map.json").read_text(encoding="utf-8")), span)
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    page = ROOT / "site" / "index.html"
    page.write_text(fill(page.read_text(encoding="utf-8"), section(d)), encoding="utf-8", newline="\n")
    print(f"상담 {d['total']:,}건 · 보여 줄 분야 {len(d['categories'])}개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
