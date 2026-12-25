"""GenRank.com API v2 를 읽는 작은 도구. 키는 환경 변수나 .env 에서만 읽고 어디에도 찍지 않는다."""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://www.genrank.com/api/v2"
ROOT = Path(__file__).resolve().parent
GAP = 6.5                                     # 분당 10번 한도 안 (대회 뒤에도 같은 코드로 돌게)


class Stop(RuntimeError):
    """더 부르면 안 되는 때 (키 거절 · 한도 소진 · 접속 제한). 다시 시도하지 않는다."""


def key() -> str:
    k = os.environ.get("GENRANK_API_KEY", "").strip()
    if not k and (ROOT / ".env").exists():
        m = re.search(r"^GENRANK_API_KEY=(.*)$", (ROOT / ".env").read_text(encoding="utf-8-sig"), re.M)
        k = m.group(1).strip().strip("\"'") if m else ""
    if not k.startswith("grk_"):
        raise Stop("GENRANK_API_KEY 가 없습니다")
    return k


class Busy(RuntimeError):
    """잠깐 뒤면 될 수 있는 실패 (연결 끊김 · 5xx)."""


class Client:
    def __init__(self, token: str, gap: float = GAP, opener=urllib.request.urlopen, sleep=time.sleep, clock=time.monotonic):
        self._token, self.gap, self._open, self._sleep, self._clock = token, gap, opener, sleep, clock
        self._last, self.calls, self.left = None, 0, {}

    def get(self, path: str, **query) -> dict:
        """연결이 끊기거나 서버가 잠깐 아플 때(5xx)만 한 번 더 부른다. 429 · 키 거절은 바로 멈춘다."""
        try:
            return self._once(path, query)
        except Busy:
            self._sleep(30)
        try:
            return self._once(path, query)
        except Busy as e:
            raise Stop(f"두 번 실패 · {e}") from None

    def _once(self, path: str, query: dict) -> dict:
        if self._last is not None:
            wait = self.gap - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)
        url = BASE + path + "?" + urllib.parse.urlencode({"language": "ko", **query})
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + self._token, "Accept": "application/json", "User-Agent": "ai-pick-duel/1.0"})
        self.calls += 1
        try:
            with self._open(req, timeout=60) as r:
                self.left = {"day": r.headers.get("X-Quota-Remaining"), "month": r.headers.get("X-Quota-Month-Remaining")}
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                d = json.loads(e.read().decode("utf-8"))
            except ValueError:
                d = {}
            raise (Busy if e.code >= 500 else Stop)(f"HTTP {e.code} {d.get('code', '')} · {path}") from None
        except (OSError, ValueError) as e:             # 시간 넘김 · 끊김 · 잘린 답
            raise Busy(f"{type(e).__name__} · {path}") from None
        finally:
            self._last = self._clock()
