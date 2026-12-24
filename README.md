# AI 픽 대결

**바로 써 보기: https://make-s0me-noise.github.io/ai-pick-duel/**

AI에게 추천해 달라고 하면 어느 브랜드를 더 자주 말할까요?
두 브랜드를 고르면 AI 여섯 곳(GPT, Claude, Gemini, 네이버 AI 브리핑, 네이버 AI 탭, 구글 AI 개요)의 답을 견주어 보여 줍니다.

- **맞혀 보기**: 다섯 문제. 어느 쪽이 더 자주 나왔는지 먼저 고르고 답을 봅니다.
- **직접 골라 보기**: 분야와 브랜드 두 개를 고릅니다. AI마다 말한 비율, 한 답에 함께 나온 횟수, 참고한 사이트, 순위 흐름을 봅니다. 대결마다 링크가 있어 그대로 보낼 수 있습니다.

## GenRank.com API를 쓴 곳

| 화면 | API |
|---|---|
| AI마다 말한 횟수, 맞혀 보기의 답 | `/categories/{key}/matrix` (AI별 `trials` · `mentions`, 최근 4주) |
| 함께 나온 횟수, 참고한 사이트 | `/categories/{key}/graph` (`edges`, `sources.links`, 최근 4주) |
| 순위 흐름 | `/categories/{key}/history` (방법의 큰 번호가 같은 주끼리만) |
| 측정이 끝났는지 | `/runs` |

- API 키는 화면에 들어가지 않습니다. 한 주에 한 번 자료를 받아 파일로 두고, 화면은 그 파일만 읽습니다.
- 한 번 받을 때 73번 부릅니다 (분야 24개 × 3번 + 측정 확인 1번). 기본 한도(하루 100번, 한 달 1,000번) 안이라 대회가 끝난 뒤에도 돌아갑니다.

## 숫자를 읽는 법

- 횟수는 GenRank.com이 잰 그대로입니다. 비율과 "더 자주 말함"은 이 화면이 그 횟수로 계산했습니다.
- 두 브랜드의 차이가 두 횟수를 더한 값의 제곱근 × 1.5보다 클 때만 "차이가 뚜렷하다"고 적습니다. 같은 질문을 여러 번 물은 자료라 엄밀한 통계 검정은 아닙니다.
- 함께 나온 횟수와 참고한 사이트(`graph`)는 순위에 넣지 않는 AI의 답까지 센 수라, AI별 횟수(`matrix`)보다 클 수 있습니다.
- 자주 말한다고 더 좋은 브랜드라는 뜻은 아닙니다.

## 직접 돌려 보기

파이썬 3.10 이상만 있으면 됩니다. 따로 설치할 것은 없습니다.

```bash
# 화면 보기 (들어 있는 자료로)
python -m http.server 8000 --directory site

# 새 자료 받기: .env 에 GENRANK_API_KEY=grk_... 를 적은 뒤
python fetch_data.py

# 시험
python -m unittest discover -s tests
```

만든 방법: 주제와 방향은 사람이 정하고, 코드와 문구는 Claude Code로 작성했습니다. 다른 라이브러리는 쓰지 않았습니다.

자료 출처: [GenRank.com](https://www.genrank.com) · Source: GenRank.com
