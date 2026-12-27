# They said — 미국 AI 답변 원문으로 하는 3분 영어 듣기

> **아침 지하철 8시, 미국 AI가 진짜 쓴 영어 문장으로 3분 듣기.**
> 미국판 GenRank.com **2026년 12월 에디션(2026-11-29 회차 · 월간)**의 AI 답변 원문(`response_text`)에서 2~4문장을 그대로 발췌해, 듣고 → 빈칸 채우기 → 뜻 확인 → 같은 카테고리의 한국판 1위 비교 코다(2026-12-20 주간)로 이어지는 정적 SSG 학습 사이트입니다.

- 상태: **공개 배포 중** — 라이브 <https://dudgy0204-cyber.github.io/they-said/> · GitHub <https://github.com/dudgy0204-cyber/they-said> (정적 HTML 97쪽 · GitHub Pages · GitHub Actions 배포 + 스포일러 감사 게이트 통과 후 배포 · 주간 자동 갱신 워크플로).
- 참가 번호 `0796` · **GenRank.com 개발·영상 공모전 2027** 개발 트랙 출품작「They said」.
- 화면 미리보기: `docs/view-home-390.png`, `docs/view-question-390.png`, `docs/view-question-answered-390.png`

| 홈 (390px) | 문제 풀이 전 (390px) | 정답 공개 후 (390px) |
|---|---|---|
| ![home](docs/view-home-390.png) | ![question](docs/view-question-390.png) | ![answered](docs/view-question-answered-390.png) |

---

## v4 업데이트 (2026-12-27 · v3 재심사 51.7/80 → 감점 3곳 정면 수정)

v3 심사에서 지적된 **첫 화면 오류 문구 · 데이터 옆 링크 0 · 갱신 코드가 기존 자료를 건너뜀 · 재방문/이어 하기 부족**을 수정했습니다. v4 빌드는 저장해 둔 응답만 사용해 **GenRank API 호출 0건**입니다.

| v3 지적 | v4에서 바꾼 것 | 보는 곳 |
|---|---|---|
| **핵심 기능 4.8/10** "첫 화면에는 문제 목록을 불러오지 못했다는 안내가 있어…" | 정적 HTML에서 `#error-banner`·`#data-error`·`#slow-banner`·`#offline-banner`·`#speech-banner` 문구를 **전부 제거**. 실제 JSON 로드 실패·오프라인 이벤트·4초 지연·스크립트 오류가 났을 때만 `assets/app.js`가 배너/카드를 **동적으로 생성**(Playwright로 실제 실패를 주입해 확인). JS 없이도 보이는 **예시 풀이 미리보기**(실제 2번 문제: 발췌 형광·보기 3개·정답·풀이 결과)를 홈 첫 HTML에 추가 | `dist/index.html` · `assets/app.js` · `docs/v4-verify.json` |
| **GenRank.com 연결 7.6/10** "데이터 옆 링크로 인정되는 수 0" · "새 회차를 주기적으로 갱신하는 실행 파일 미확인" | 모든 데이터 줄/카드 **바로 옆에** `<cite class="gr-cite">` 로 실제 `https://www.genrank.com/...`원문 링크 표시(화면엔 `genrank.com/...` 주소 + 측정 주). 홈에만 197개 `<cite>`·255개 GenRank 링크(고유 138개), 전 HTML 2,130개 `<cite>`·3,395개 링크. `scripts/fetch_genrank.py`를 **회차별 캐시**(`weeks/{week_start}/{lang}/...`)로 고쳐 새 회차가 오면 기존 파일을 건너뛰지 않고 새로 받게 했고 `--latest`·`--week-start`·`--force`를 추가. `derive_dataset.py`는 회차별 캐시를 먼저 읽고 회차가 다르면 명확히 실패 | `dist/index.html` · `dist/q/<slug>/index.html` · `scripts/fetch_genrank.py` · `.github/workflows/refresh-data.yml` |
| **독창성·사용자와 문제** | 정답 직후 결과 줄에 **다음 1문제 바로 풀기**(모든 60문제에서 다음 문제로 연결, 마지막 문제는 처음으로)와 오답일 때만 **오답 복습** 버튼. 하단 **AI 6곳 답변 나란히 비교** 표(모델별 먼저 꼽은 이름 · 단어·초 · GenRank.com 원문)와 각 발췌 원문 링크. **이번 주 실제 변화** 카드: 저장된 `2026-12-27` 주간 응답으로 계산한 라면·간편식 3위 교체(노브랜드 → 햇반), 농심 신라면 118.7→120.2, 노브랜드 3→7위·CU 12→8위, 라면 3질문 18답변 중 나트륨 mg 숫자를 적은 답 2개(모두 Google AI Overviews) 표시 — `scripts/derive_weekly_update.py` → `data/they-said/weekly-update.json` | `dist/index.html#weekly-update` · `dist/q/<slug>/index.html#clips-spoiler` · `dist/c/products-food-instant/index.html` |

- v4 빌드·검증: `python3 scripts/derive_weekly_update.py` → `python3 scripts/build.py` → `python3 scripts/audit_spoiler.py --label v4 --out docs/spoiler-audit.json` → `python3 scripts/audit_gate.py docs/spoiler-audit.json` → `LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/verify_v4.py` → `... python3 scripts/measure.py`
- v4 검증 결과: 스포일러 3중 누출 0/60 · 코다·비교 상자 접힘 60/60 · 키 접두사 0 · 정적 HTML 오류 문구 0(홈·문제·라이브러리·예측·카테고리·에디션) · 정상 로드 시 배너 0 · 실제 JSON 실패/오프라인/지연 배너 동적 생성 확인 · 320/360/390/430/1280px 넘침 0px · 콘솔 오류 0 · 대화형 75항목 통과 (`docs/v4-verify.json` · `docs/mobile-measure.json`)
- v4 스크린샷: `docs/v4-home-top-390.png` · `v4-home-example-390.png` · `v4-home-weekly-390.png` · `v4-home-fact1-390.png` · `v4-question-wrong-390.png` · `v4-question-correct-390.png` · `v4-question-compare-table-390.png` · `v4-category-390.png` · `v4-predict-390.png` · `v4-home-top-1280.png` · `v4-home-weekly-1280.png`
- 알아 둘 것: `2026-12-27` 주간은 일요일 기본 한도(10/분·100/일) 때문에 이미 저장해 둔 라면·간편식 순위 1개 주제와 라면 질문 3개 응답만 반영했습니다. 30개 주제 전체 갱신은 다음 자동 갱신(월요일 12:00 KST)에서 회차별 캐시로 이어집니다.

---

## 호출하는 GenRank API 경로 (한눈에 · 코드가 실제로 부르는 URL만)

Base URL `https://www.genrank.com/api/v2` · 전부 `GET` · 인증 `Authorization: Bearer $GENRANK_API_KEY` (환경변수로만)

| # | 라우트 | 파라미터 | 호출 | 무엇에 썼나 | 부르는 코드 |
|---|---|---|---:|---|---|
| 1 | `GET /categories` | `language=en` · `ko`, `limit=1000` | 캐시 없을 때 2회(자동 갱신) | 카테고리 622개 key·이름 확인 (`categories_en.json` · `categories_ko.json`) | `scripts/fetch_genrank.py phase1` |
| 2 | `GET /categories/{key}/rankings` | `language=en`, `week=2026-11-29`, `limit=5` | 30 | 미국판 1~5위 → 코다·카테고리 페이지·발견 카드 | `scripts/fetch_genrank.py phase1` |
| 3 | `GET /categories/{key}/questions` | `language=en`, `limit=5` | 30 | 질문 slug·문장 목록 → 60문제 선정 | `scripts/fetch_genrank.py phase1` |
| 4 | `GET /categories/{key}/rankings` | `language=ko`, `week=2026-12-20`, `limit=3` | 30 | 한국판 1~3위 → **코다**·예측 게임 | `scripts/fetch_genrank.py phase1` |
| 5 | `GET /questions/results` | `language=en`, `slugs=…` (50 + 10) | 요청 2 · **질문 60건 차감** | 60질문 × AI 6곳 `response_text` · `entities` · `citations` · `week_start` | `scripts/fetch_genrank.py phase2` |
| 6 | `GET /runs` | `language=en` · `ko` | 2 (자동 갱신 회차 확인) | 회차 상태·방법론 버전·최신 `completed` 회차 확인 | `scripts/fetch_genrank.py weeks` |

- **런타임 API 호출 0 · API 키 0** — 위 호출은 전부 빌드 타임(`scripts/fetch_genrank.py`)뿐이고, `dist/`는 정적 HTML/CSS/JS/PNG/XML입니다.
- 키는 `GENRANK_API_KEY` 환경변수에서만 읽습니다. 저장소 전체 API 키 접두사 검사(`scripts/audit_spoiler.py`) **0건**, `dist/`에도 키·토큰 값 0건.
- 이번 에디션 수집 실측(2026-12-26): **151건** 사용(초기 확인 1 + 1~4번 90 + `/questions/results` 질문 60건) → 잔여 825 / 1,000 · 이번 달 9,891 / 10,000.

### 데이터 갱신 명령 (스크립트 위치 `scripts/`)

```bash
cd work/they-said-app
export GENRANK_API_KEY="…"                                # vault 명명 비밀값 GENRANK_API_KEY — 파일·로그에 쓰지 않음
python3 scripts/fetch_genrank.py weeks                    # (자동 갱신) GET /runs → 최신 completed 회차 확인
python3 scripts/fetch_genrank.py phase1                   # weeks.json 의 회차로 회차별 캐시(weeks/{week}/)에 수집
python3 scripts/fetch_genrank.py phase1 --latest           # /runs 확인(2요청) 후 최신 회차로 바로 수집
python3 scripts/fetch_genrank.py phase1 --week-start 2026-12-27 --lang ko   # 회차 직접 지정
python3 scripts/fetch_genrank.py phase2                   # 60질문 /questions/results?language=en (2요청 · 60건 차감)
python3 scripts/derive_dataset.py                         # 원본 JSON → data/they-said/dataset.json
python3 scripts/build.py                                  # 정적 SSG → dist/ (HTML 97쪽 · OG PNG)
python3 scripts/audit_spoiler.py --label after --out docs/spoiler-audit.json   # 스포일러 전수 감사
python3 scripts/audit_gate.py docs/spoiler-audit.json     # 배포 게이트 (CI 와 같은 검사)
```

### 주간 자동 갱신 — [`.github/workflows/refresh-data.yml`](.github/workflows/refresh-data.yml)

| 항목 | 내용 |
|---|---|
| 언제 | `schedule: cron "0 3 * * 1"` = **매주 월요일 03:00 UTC (월요일 12:00 KST)** + `workflow_dispatch` 수동 실행 |
| 왜 월요일인가 | GenRank API 한도는 **일요일 KST 에 10/분 · 100/일**(기본값)로 내려갑니다. 회차 전체 수집은 약 151건이 필요해 일요일 하루 한도(100)로는 부족하고, 새 한국판 주간 회차(일요일 00:00 KST 시작)도 일요일 밤~월요일에 `completed`가 됩니다. 그래서 월요일 12:00 KST에 돌립니다. |
| 키가 있을 때(`secrets.GENRANK_API_KEY`) | `GET /runs` 로 최신 `completed` 회차 확인 → **새 회차일 때만** `fetch_genrank.py phase1·phase2` → `derive_dataset.py` → `build.py` → **스포일러·키 감사 게이트(`audit_gate.py`)** → 커밋·push → GitHub Pages 배포 |
| 새 회차가 없을 때 | "변경 없음" 안내만 남기고 정상 종료 (재빌드·커밋 없음) |
| 한도가 부족할 때 | `weeks.json` 의 남은 일·월 한도가 160 미만이면 받지 않고 정상 종료 — 기존 자료 유지 + `::notice` 안내 (예: 12월 말 월 한도 잔여 109) |
| 키가 없을 때 | **실패하지 않음** — API 호출·재빌드·커밋 없이 기존 커밋 자료를 유지하고 `::notice` 안내 로그만 남김 |
| 평문 키 | 0건 — `${{ secrets.GENRANK_API_KEY }}` 는 `env:` 로만 넘기고 출력·파일·커밋에 쓰지 않음 |

---

## v3 업데이트 (2026-12-26 · v2 재심사 57.3/80 → 남은 감점 5항목 저격)

v2 심사위원 6명이 남긴 감점 평을 실측 데이터로 정면 반영했습니다. (v1 47.3 → v2 57.3 → v3 재제출)

| 감점 항목 | v3에서 바꾼 것 | 보는 곳 |
|---|---|---|
| **안정성** (+1 · 6명 중 4명) "README에서 호출하는 API 경로를 확인할 수 없습니다" | **호출하는 GenRank API 경로 표를 이 README 맨 위로 이동** — 코드가 실제로 부르는 URL 6개만, 부르는 스크립트(`scripts/fetch_genrank.py phase1/phase2/weeks`)·갱신 명령·자동 갱신 링크까지 한 표에 | 이 README 맨 위 |
| **GenRank.com 연결** (+2 · 0/2) "새 측정 주가 나오면 다시 가져오는 갱신 방법은 확인되지 않습니다" | **주간 자동 갱신 워크플로** `.github/workflows/refresh-data.yml` — 월요일 03:00 UTC(12:00 KST) + 수동 실행, `secrets.GENRANK_API_KEY`가 있을 때만 `/runs` 확인 → fetch → derive → build → 감사 게이트 → 커밋 → 배포, 없으면 기존 자료 유지 + 안내 로그. 게이트는 `scripts/audit_gate.py` 로 `pages.yml` 과 공용 | `.github/workflows/refresh-data.yml` |
| **핵심 기능** (+2.5 · 2.5/5) "실제 문제 화면에서 이어지는 행동은 확인되지 않습니다" | **`바로 해 보기` 4가지(복습함 저장 · 한·미 1위 비교 · 같은 주제/난이도 이어풀기 · 표현 카드+출처 복사)를 정답 전에도 정적 HTML에 미리보기로 노출** — 잠금 배지(`#na-lock`) + `aria-disabled="true"`, 빈칸 보기에서 정답을 고르면 즉시 켜짐(`assets/app.js::unlockNextActions`) | `dist/q/<slug>/index.html#next-actions` |
| **데이터의 새 쓰임** (+4.2 · 0.8/5) "발견 카드 5개는 집계 수준" | 단순 집계 5개 → **미국 AI vs 한국 AI 대조·예측형 발견 5개**(전부 `scripts/discoveries.py` 코드 계산값): ① 30개 주제 중 1위가 같은 주제는 1개(29개 주제 1위 교체 · 한국판 1위가 미국판 5위 안에 드는 주제 4개) ② 똑같은 영문 이름 10곳 중 5곳이 한국판에서 더 높음(SmartThings 미국판 5위 → 한국판 1위) ③ 모델별 답변 길이 Gemini 3.5 Flash-Lite 56.4단어 vs Microsoft Copilot 42.6단어(1.3배) ④ 한·미가 1위로 같은 곳을 꼽은 유일한 주제는 항공사(2위까지 같음) ⑤ `shopping.google.com` 42회는 전부 Google 2개 모델 몫, 나머지 4개 모델 0회 | `dist/index.html#facts` · `dist/about/index.html` |
| **독창성** (+4.2 · 0.8/5) "영어 듣기 퀴즈 형식이라 새롭지 않음" | **30초 예측 게임 「누가 1위라 말했을까?」** — 같은 주제에서 미국 AI와 한국 AI가 1위로 꼽은 이름을 4지선다로 6번(3개 주제 × 2단: 미국판 → 한국판) 예측. 정답·순위는 접힌 상자(`details.pg-reveal`, 기본 접힘)에 있고 보기를 고르면 열림. 문제 60개의 정답 이름과 겹치지 않는 주제 3개(선케어 · 스낵 · 수면 용품)만 사용 → **스포일러 0** | `dist/predict/index.html` · 홈 상단 `#predict` · 내비 `1위 예측 게임` |

- v3 빌드: `python3 scripts/discoveries.py` → `python3 scripts/build.py` → `python3 scripts/audit_spoiler.py --out docs/spoiler-audit.json` → `LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/measure.py` → `LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/verify_v3.py`
- v3 검증: 스포일러 감사 — 문제 60쪽 3중 누출 0/60 · 코다·AI 6곳 발췌 접힘 60/60 · **예측 게임 `details.pg-reveal` 6/6 접힘 · 문제 정답 누출 0** · 키 접두사 0 (`docs/spoiler-audit.json`) · `docs/v3-verify.json` · `docs/mobile-measure.json` (320/360/390/430/1280px 넘침 0px · 콘솔 오류 0)

---

## v2 업데이트 (2026-12-26 · 예선 심사평 4항목 반영)

예선 AI 심사위원 6명이 짚은 감점 항목을 정면으로 반영한 v2입니다. (1차 47.3 / 80 → 재심사 제출)

| 감점 항목 | v2에서 바꾼 것 | 보는 곳 |
|---|---|---|
| **데이터의 새 쓰임** (+5) | `scripts/discoveries.py`가 `dataset.json`에서 직접 계산한 **발견 사실 5개**를 홈 상단 `데이터에서 새로 찾은 사실` 카드로 게시 — ① 한·미 순위에 똑같은 영문 이름으로 오른 곳 10곳/7개 주제 ② 정답 이름 언급률 238/284편(83.8%)·문제당 평균 3.97곳 ③ 모델별 문장 길이 24.4단어 vs 16.8단어 ④ 인용 출처 1위 shopping.google.com 42/819회 ⑤ 284편=14,769단어·약 96분, 최다 언급 Google Translate(8편). 각 카드에 계산 근거 문장과 해당 문제·GenRank.com 링크 | `dist/index.html#facts` · `docs/v2-home-390.png` · `docs/v2-verify.json` |
| **핵심 기능** (+5) | 정답 확인 직후 **`바로 해 보기`** 패널 — ① 이 문제 복습함에 담기(localStorage `ts:saved`, aria-pressed 토글) ② 한·미 AI 1위 바로 비교(코다 펼치고 이동 + GenRank.com 미국판·한국판 링크) ③ 같은 주제 다음 문제 / 약점 난이도(`?level=A2|B1`) 연습 ④ 표현 카드 복사(정답 문장·표현·출처 GenRank.com URL까지 한 번에). 홈에는 `지금 바로 시작: 오늘의 3문제`, `복습함 보기` CTA | `dist/q/<slug>/index.html#next-actions` · `docs/v2-answered-390.png` |
| **GenRank.com 연결** (+5) | **정적 HTML(JS 실행 전)에 `https://www.genrank.com/...` 링크를 직접 삽입** — 홈(오늘의 3문제·발견 카드·대조 카드·주제 30개), 문제 60쪽, 카테고리 30쪽, 라이브러리, 에디션, 소개, 오프라인, 404 전 페이지. 홈 `dist/index.html` 정적 링크 **139개(고유 122개)** — 전부 dataset.json의 실제 `url_en`·`url_ko`(API 응답의 en-us/ko-kr 카테고리·질문·엔티티 URL)만 사용 | `grep -o 'https://www.genrank.com[^"]*' dist/index.html \| wc -l` |
| **안정성** (+3) | ① 전체 60문제 빈 결과 안내 `#lib-empty` + `#lib-reset` 필터 초기화(검색·난이도·복습함 필터 모두 해제) ② Web Speech 음성 목록 로딩 중 안내(`onWaiting`)·3.5초 지연 시 대본 자동 공개+`onSlow` 안내 ③ `navigator.onLine` 오프라인 배너(`#offline-banner`, online/offline 이벤트) ④ 페이지 자료(JSON) 로드 실패 카드(`#data-error`)·4초 로딩 감시 배너(`#slow-banner`)·스크립트 오류 배너(`#error-banner`) + [다시 시도] ⑤ 상태 안내 페이지(`offline/`)가 실제 구현과 같은 5가지 상태를 설명 | `dist/offline/index.html` · `docs/v2-verify.json` |
| **독창성** (+4.2 보너스) | 홈 첫 화면에 **`미국 AI vs 한국 AI — 같은 질문, 다른 1위`** 미니 대조 카드 3장(커피·오디오·스마트홈) — 미국판 1위·한국판 1위·점수·순위 이동(예: Apple AirPods Pro 3 미국판 2위→한국판 1위) | `dist/index.html#vs` |

- 빌드: `python3 scripts/discoveries.py`(발견 계산) → `python3 scripts/build.py` → `python3 scripts/audit_spoiler.py` → `LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/measure.py` → `LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/verify_v2.py`
- 검증: 스포일러 감사 3중 0/60 · 키 접두사 0 · 320/360/390/430/1280px 가로 넘침 0px · 콘솔 오류 0 · v2 기능 실측 50항목 `docs/v2-verify.json`

---

## ① 무엇인지

| 항목 | 내용 |
|---|---|
| 한 줄 | 미국 AI 6곳이 `best …` 질문에 쓴 **진짜 영어 문장**을 2~4문장 발췌로 듣고, 빈칸에 들어갈 이름을 고르고, 같은 카테고리의 한국판 1위와 비교합니다. |
| 누가·언제·왜 | 영어 A2→B1을 목표로 하는 취준생·직장인, **아침 지하철 8시** 이어폰으로 3문제(약 3분). 자기 전에는 틀린 문장 한두 개. |
| 첫 화면 한 줄 | `아침 지하철 8시, 미국 AI가 진짜 쓴 영어 문장으로 3분 듣기.` + 바로 `오늘의 3문제 듣기` 버튼 |
| 에디션 표기 | 모든 화면 머리·발바닥에 **2026년 12월 에디션 (2026-11-29 회차 · 월간)** · 한국판 2026-12-20 주간 · **출처: GenRank.com** |
| 문제 회전 | **"매일 다른 문제"** — 같은 60문제를 KST 날짜마다 다른 순서로 하루 3문제씩 (문구는 "매일 다른 문제"로만 표기, **스트릭 없음**) |
| 개인화 | 난이도(A2·B1) × 주제(음식·집·테크·뷰티·여행·앱·운동) 선택 → 오늘의 3문제가 조건에 따라 달라짐. `다음 3문제` · 오늘 푼 문제 localStorage 저장 · 틀린 문장 복습 목록 · 클립보드 복사 |
| 흐름 | ① [듣기] → 대본 가려짐, 브라우저 영어 음성(en-US, 0.8×/1.0×) → ② 보기 3개에서 빈칸 고르기 → ③ 정답 문장 노란 형광 + 다시 듣기 → ④ 발췌 표현 뜻 확인 → ⑤ **한국판 1위 비교 코다** → ⑥ 이전/다음 문제 |
| 데이터 | 카테고리 **30개** · 질문 **60개** · AI 6곳 답변 발췌 **284편**(가장 많은 질문 6편, 가장 적은 질문 3편) · 난이도 A2 49 / B1 11 |
| 런타임 | API 호출 **0** · API 키 **0** (빌드 타임에만 수집). 순수 정적 HTML/CSS/JS/PNG/XML |
| 로그인·추적 | 없음. 오늘 푼 문제·틀린 문장은 기기(localStorage)에만 저장 |

### 데이터 수집 결과 (2026-12-26 토요일 KST)

| 항목 | 값 |
|---|---|
| 선택 카테고리 | 30개 (음식 7 · 집·주방 3 · 테크 6 · 뷰티·건강 3 · 여행·숙소 4 · 앱·서비스 3 · 운동·습관 4) — `categories_en.json` · `categories_ko.json` 교차 확인한 실제 key |
| 캐시 위치 | `downloads/genrank-2027/data/they-said/` (`en/rankings/*.json` 30 · `en/questions/*.json` 30 · `ko/rankings/*.json` 30 · `en/qresults/batch-1.json` 50 + `batch-2.json` 10 · `selection.json` · `fetch-log.jsonl`) |
| 파생 데이터 | `work/they-said-app/data/they-said/` (`dataset.json` · `meta.json` · `categories.json` · `questions.json`) |
| 오늘 사용 한도 | **151건** (976 → **825 / 1,000**) · 이번 달 **9,891 / 10,000** · 내일(일)은 기본 한도(10/분·100/일)라 갱신 작업을 걸지 않음 |
| 수집 시각 | 2026-12-26 18:17 KST (phase2 완료) · `fetch-summary.json` |
| 미국판 회차 | 2026-11-29 · 월간 에디션 · 방법론 v5.1 · 회차 `completed` · 질문 3,486 / 3,486 |
| 한국판 회차 | 2026-12-20 주간 · 방법론 v7.2 · 회차 `completed` · 질문 2,938 / 2,938 |

---

## ② 로컬 실행·빌드 방법

요구: Python 3.12 · (OG 이미지 생성 시) Pillow · (실측 재실행 시) Playwright + Chromium headless. 정적 결과물(`dist/`)만 볼 때는 아무것도 필요 없습니다.

```bash
cd work/they-said-app

# (1) 다시 수집할 때만 — 키는 환경변수로만 읽고 파일·로그·저장소에 쓰지 않음
export GENRANK_API_KEY="…"        # vault 명명 비밀값 GENRANK_API_KEY
python3 scripts/fetch_genrank.py phase1   # 30개 카테고리 en 순위·en 질문 목록·ko 순위 (90요청, 분당 30건 스로틀)
python3 scripts/fetch_genrank.py phase2   # 선택한 60질문의 /questions/results?language=en (60건 차감)

# (2) 원본 JSON → 학습 데이터셋(발췌·퀴즈·코다) 파생
python3 scripts/derive_dataset.py

# (3) 정적 SSG 빌드 → dist/
python3 scripts/build.py                       # 기본 SITE_URL=https://dudgy0204-cyber.github.io/they-said (GitHub Pages 서브패스)
SITE_URL="https://<다른 배포 도메인>" python3 scripts/build.py   # canonical·og:url·sitemap 주소를 다른 도메인으로

# (3-1) 스포일러 전수 감사 (60문제: 빈칸 밖 정답 노출 0 · clips-spoiler 기본 접힘 · 키 접두사 0)
python3 scripts/audit_spoiler.py --out docs/spoiler-audit.json
# no-JS Chromium 실측까지:  LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/audit_spoiler.py --playwright

# (4) 로컬 확인
python3 -m http.server 8080 --directory dist   # http://localhost:8080/index.html

# (5) 실측·스크린샷 재생성 (선택)
LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/measure.py
```

- `SITE_URL` 은 `canonical` · `og:url` · `og:image` · `sitemap.xml` · `robots.txt` 에만 쓰입니다. 기본값은 GitHub Pages 서브패스 `https://dudgy0204-cyber.github.io/they-said` 이고, 다른 도메인에 올릴 때만 `SITE_URL=…` 로 덮어씁니다. 페이지 안의 링크·자원은 전부 상대경로(`./`, `../`)라 `/they-said/` 서브패스에서 그대로 동작합니다(404.html 은 예외적으로 GitHub Pages 가 없는 경로 그대로서 서빙하므로 사이트 절대 URL 로 빌드됩니다).
- 빌드 스크립트는 `dist/` 를 매번 새로 만듭니다. OG 이미지 91장(`dist/assets/og/`: 홈 1 · 문제 60 · 카테고리 30)을 Pillow로 생성합니다(`--no-og` 로 생략 가능).
- `fetch_genrank.py` 는 파일이 이미 있으면 건너뜁니다(중단 후 재개). `X-RateLimit-*` · `X-Quota-*` 헤더를 읽고 429 `Retry-After` 를 따르며, 60초 창에 26요청까지만 보냅니다.

### 파일 구조

```
work/they-said-app/
├─ README.md
├─ .gitignore                    # __pycache__·*.pyc·임시 파일·키 파일(.env 등) 제외
├─ .github/workflows/pages.yml   # GitHub Pages 정적 배포 워크플로우 (dist/ 업로드 + 스포일러 감사 게이트 · API 키 불필요)
├─ assets/
│  ├─ style.css                  # 에디토리얼 신문·라디오 대본 톤 (그라데이션·그림자·이모지 0)
│  └─ app.js                     # Web Speech API 낭독, 오늘의 3문제, 퀴즈, 복습(localStorage)
├─ scripts/
│  ├─ fetch_genrank.py           # GenRank API v2 캐시 수집 (키는 env에서만)
│  ├─ derive_dataset.py          # 원문 클리닝·규칙 기반 2~4문장 발췌·퀴즈·코다·뜻풀이
│  ├─ build.py                   # SSG: 97 HTML · sitemap.xml · robots.txt · OG PNG
│  ├─ audit_spoiler.py           # 스포일러 전수 감사 (빈칸 밖 정답 0 · clips-spoiler 접힘 · 키 접두사 0)
│  └─ measure.py                 # Playwright 실측(320/360/390/430/1280) · 상호작용 · 스크린샷
├─ data/they-said/               # 파생 JSON (dataset · meta · categories · questions)
├─ docs/
│  ├─ mobile-measure.md / .json  # 폭 실측표 · 상호작용 로그 · 콘솔 오류 0
│  ├─ spoiler-audit.md / .json   # 스포일러 전수 감사 (최종) · spoiler-audit-before.json = 수정 전 · spoiler-audit-coda-before.json = 코다 수정 전
│  ├─ clip-report.md             # 60문제 대표 발췌 품질 검수용 리포트
│  ├─ screen-*.png               # 전폭(full-page) 캡처 11장
│  └─ view-*.png                 # 뷰포트 캡처 9장 (README 삽입용 · coffee 수정 전/후 2장 포함)
└─ dist/                         # 빌드 산출물 (정적 HTML 97쪽 + assets + data 사본)
   ├─ index.html                 # 홈: 오늘의 3문제 · 난이도/주제 · 복습 · 주제 30개
   ├─ q/<slug>/index.html  ×60   # 문제 페이지 (대본·빈칸·퀴즈·뜻·코다·6곳 발췌·이전/다음)
   ├─ c/<key>/index.html   ×30   # 카테고리 페이지 (미국판 5위 · 한국판 3위 · 질문 2개)
   ├─ library/index.html         # 전체 60문제 (검색·난이도 필터)
   ├─ w/2026-12/index.html       # 2026년 12월 에디션 기록
   ├─ about/index.html           # 소개·방법·자체 계산 표시·AI 도구 고지
   ├─ offline/index.html         # 자료 상태 안내 (API 오류·빈 결과·느린 응답·음성 미지원)
   ├─ predict/index.html         # 30초 예측 게임 「누가 1위라 말했을까?」 (3주제 × 2단 · 정답은 details)
   ├─ 404.html · robots.txt · sitemap.xml (96 URL)
   └─ assets/ (style.css · app.js · og/ ×91)
```

---

## ③ API 경로 상세 기록 (v1 → v3)

호출하는 API 경로 표는 **README 맨 위 「호출하는 GenRank API 경로」로 옮겼습니다** (v3 · 안정성 지적 반영). 아래는 남은 보충 기록입니다.

- 이번 에디션 수집 실측: **151건 사용** (1~4번 90요청 + `/questions/results` 질문 60건 + 초기 헤더 확인 1건) → **잔여 825 / 1,000** · 이번 달 9,891 / 10,000 (2026-12-26).
- 자동 갱신(`refresh-data.yml`) 1회의 최대 사용량: `/runs` 2 + `/categories` 2(캐시 없을 때) + phase1 90 + `/questions/results` 2요청(질문 60건 차감) = 약 154건 → 회차 전체 재수집은 월~토에만 돌립니다(일요일 KST는 10/분·100/일).
- API 키는 `GENRANK_API_KEY` 환경변수에서만 읽습니다. 저장소 전체에서 API 키 접두사 문자열 grep 결과 **0건**, `dist/` 어디에도 키·토큰 값이 없습니다.
- 응답 데이터는 `downloads/genrank-2027/data/they-said/` 에 원본 그대로 캐시했고(GitHub Actions 체크아웃에서는 `.cache/genrank/they-said/`, `.gitignore` 처리), 공개 산출물(`dist/data/they-said.json`)에는 학습에 쓰는 필드만 들어 있습니다(자체 발췌 점수 등 내부 값 제외).
- 이용약관 §3 준수: **지수 전체 재판매·복제가 아니라 2~4문장 학습용 인용 + 원문 링크 + 측정 주 표기** 구조입니다. 화면 곳곳과 모든 데이터 줄에 `출처: GenRank.com` 이 있습니다.

---

## ④ 심사 항목 → 볼 화면/코드 매핑 표

| 심사 항목(배점) | 볼 화면 (로컬 `dist/`) | 코드·자료 근거 |
|---|---|---|
| **독창성** 10 | 홈 첫 화면: `미국 AI가 'best'라고 말할 때, 어떤 영어를 쓸까?` · `아침 지하철 8시…` → `q/coffee-brands/` 대본·빈칸·코다 | 236작 제목에 영어 듣기 도구 없음(기획 조사). 같은 날짜·조건이면 같은 3문제, 날짜·난이도·주제·setIndex에 따라 달라짐 → `scripts/build.py::pick_today`, `assets/app.js::seededShuffle` · "매일 다른 문제" · "2026년 12월 에디션(2026-11-29 회차)" · 스트릭 없음 |
| **데이터의 새 쓰임** 10 | 문제 페이지: 대표 발췌(빈칸) + `이 질문에 답한 AI 6곳 발췌` + `한국판 1위 비교 코다`(미국판 1위 vs 한국판 1위) | `scripts/derive_dataset.py::extract_clip` (원문 클리닝 → 2~4문장 연속 창 점수화) · `clean_response` · `entity_in_sentence`(숫자 충돌 검사로 오매칭 방지) · `coda`(ko rankings) — 다른 곳에서 구할 수 없는 형태의 `response_text` 원문 발췌+미·한 1위 대조, 각각 근거 링크·측정 주 |
| **사용자와 문제** 10 | 홈 히어로 한 줄 + **`오늘의 3문제 듣기`** 버튼 (설명 없이 바로 재생) · 문제 페이지 `듣기 (0:21)` · `0.8×/1.0×` · `스크립트 가리기` | `assets/app.js::initHome` (`playAllFrom`), `initQuestion::playFeatured` — 날짜별 3문제로 다시 찾아올 이유, 오늘 푼 문제·복습 저장 |
| **핵심 기능** 10 | 문제 페이지: 듣기 → 보기 3개 → 정답/오답 · 빈칸 채움 · `정답 문장 다시 듣기` · `이 발췌의 표현`(뜻) · `한국판 1위 비교 코다` · 이전/다음 문제. 홈: `다음 3문제 열기` · `오늘의 3문제 복사` · `복습 목록 복사` · 전체 60문제 검색 | `app.js::revealAnswer`(빈칸 `filled`, `ts:wrong` 저장, `ts:solved`), `glossary_for`(표현 사전), `initLibrary`, `copyText` |
| **디자인과 만듦새** 10 | `docs/view-home-390.png` · `view-question-390.png` · `view-question-answered-390.png` · `docs/screen-*.png` · `docs/mobile-measure.md` | `assets/style.css`: 종이 `#F4EFE3` · 먹 `#17150F` · 붉은 편집점 `#B23A2A` · 형광펜 `#F6E6A4`/`#F1C84B` · 세리프 제목 + 산세리프 본문, 괘선·행 번호 대본, 카드·그라데이션·그림자·이모지·빈말 0건 |
| **검색 노출** 10 | `dist/index.html` · `q/<slug>/index.html` ×60 · `c/<key>/index.html` ×30 · `sitemap.xml`(96 URL) · `robots.txt`(Allow) | 97쪽 모두 고유 `<title>`·`<meta name="description">`(중복 0)·`og:title`·`og:description`·`og:image`·`canonical`·JSON-LD. 첫 HTML에 본문·`<style>` 핵심 CSS 인라인 + `assets/style.css` 로드. JS 꺼짐 측정: `nojs_h1`·`nojs_script_lines=2`·`nojs_clip_rows=5`·`nojs_coda_links=14`·`nojs_has_source=True` (`docs/mobile-measure.json`) |
| **GenRank.com 연결** 10 | 모든 문제 페이지의 **발췌 줄마다**(6곳 각각) `출처: GenRank.com 질문 원문` 링크 + `측정 주: 2026-11-29 회차 (12월 월간 에디션)` · 코다의 각 순위 줄마다 브랜드 페이지 링크 + 측정 주 · 카테고리 페이지 순위 줄마다 링크 + 측정 주 | `scripts/build.py::rank_rows` · `build_question`(clip-source) · 카테고리 페이지 · 화면 머리글·바닥글 `출처: GenRank.com`. 링크는 카드가 아닌 **자료 줄**에 배치. 회차 갱신: `fetch_genrank.py` → `derive_dataset.py` → `build.py` 재실행(주별 JSON 고정) |
| **안정성** 10 | `offline/index.html`(API 오류 503 · 빈 결과 · 느린 응답 · 음성 미지원), `404.html`, 각 문제 페이지의 음성 오류 상태 문구 | 키 env만(저장소 내 키 접두사 검색 0건), `app.js::store` localStorage 차단 시 메모리 폴백, `speech` 미지원·`onError` 시 대본 복원+안내, 빈 필터 결과 시 전체 pool 폴백. README 이 문서 |
| **확산: 써 본 사람** 10 | (아직 없음) GitHub 공개 저장소·스타·포크 | 공개 저장소 <https://github.com/dudgy0204-cyber/they-said> · GitHub Pages <https://dudgy0204-cyber.github.io/they-said/> 배포 완료 (스타·포크는 아직 0) |
| **확산: 알린 글과 영상** 10 | (아직 없음) 시연 영상·소개 글 3곳 | 배포 완료 · 영상·소개 글은 아직 |

### 상태별 안내 문구 (실제 화면)

| 상태 | 문구 | 위치 |
|---|---|---|
| API 오류 503 | `새 회차 자료를 아직 받지 못했습니다` · 지금은 마지막 회차(2026-11-29) 자료 | `offline/index.html` (`#state-demo`), [다시 시도] 데모 |
| 빈 결과 | `이 조건에 맞는 문제가 없습니다` — [전체]로 바꾸거나 다른 주제 | `offline/index.html` + `app.js` 필터(빈 pool → 전체 pool) |
| 느린 응답 | `평소보다 늦게 응답하고 있습니다` + 스피너 + [다시 시도] | `offline/index.html` |
| 음성 미지원/재생 실패 | `이 브라우저에서 영어 음성을 재생하지 못했습니다(음성 엔진 없음·차단). 스크립트를 읽어 보세요.` | `app.js` `onError`, 배너 `#speech-banner`, `offline/index.html` |
| localStorage 차단 | 오류 없이 메모리 저장으로 폴백 | `app.js::store` |
| 없는 주소 | `페이지를 찾지 못했습니다` | `dist/404.html` |

---

## ⑤ 모바일 폭 실측표

측정: 2026-12-26 KST · Playwright(Chromium headless 161) · 로컬 정적 서버(`dist/`) · 페이지 10개(홈 · 전체 60문제 · 12월 에디션 · 안내 · 자료 상태 · 문제 3개 · 카테고리 · 404) · 상세 `docs/mobile-measure.md` · 원본 `docs/mobile-measure.json`.

| 폭 | 테스트 페이지 | 최대 가로 넘침 (`scrollWidth − innerWidth`) | 넘침 0 페이지 | 콘솔 오류 | 44px 미만 컨트롤* | 터치 타깃 최소 |
|---:|---:|---:|---:|---:|---:|---|
| **320px** | 10 | **0px** | 전부 0 | **0** | **0** | 44×44px |
| **360px** | 10 | **0px** | 전부 0 | **0** | **0** | 44×44px |
| **390px** | 10 | **0px** | 전부 0 | **0** | **0** | 44×44px |
| **430px** | 10 | **0px** | 전부 0 | **0** | **0** | 44×44px |
| 1280px (데스크톱) | 10 | 0px | 전부 0 | 0 | 0 | 44×44px |

\* 문장 속 인라인 텍스트 링크(WCAG 2.5.5 인라인 예외)를 뺀 버튼·단독 링크·요약·입력의 최소 크기. 390px 기준 44px 미만 0개(수정 전 90개 → 수정 후 0개).

### 390px 상호작용 실측 (콘솔 오류 0건, `docs/mobile-measure.json`)

| 시나리오 | 결과 |
|---|---|
| 홈 오늘의 3문제 | 3개 렌더 · `2026-12-26` 기준 `travel-booking-sites-offer-deals`, `smart-speakers-capable-reliable`, `products-better-sleep` (빌드 정적 HTML과 JS 결과 동일) |
| 주제 칩 `음식·음료` | 3문제 교체(`soft-drinks-people-cutting-back-sugar` …) · `aria-pressed=true` |
| 오늘의 3문제 듣기 / 개별 듣기 | 상태 문구 전환 · `aria-pressed` 토글 (헤드리스에는 영어 음성 엔진이 없어 실제 소리는 미검증 — 아래 한계) |
| 문제 풀기(일부러 오답) | 결과 표시 + `is-wrong` · 빈칸 `La Colombe` 채움 · 보기 비활성 · 정답 `C` 표시 · `ts:wrong` 1건 · `ts:solved` 1건 |
| 대표 발췌 빈칸 2개 동시 공개 (`coffee-brands`) | 정답 전 `#script-blank` 1 + `.blank-extra` 1 모두 `filled=false` → 보기 클릭 후 `['blank filled','La Colombe']`·`['blank blank-extra filled','La Colombe']` 둘 다 노란 형광 |
| 하단 `AI 6곳 발췌` 스포일러 (`#clips-spoiler`) | 처음 `open=false` · 안내 `AI 6곳 원문 발췌 모두 보기 (정답 확인 후 열기 권장)` → 정답 공개 시 `open=true` 자동 열림 · 안내 `(정답 공개됨)` |
| 코다 스포일러 (`#coda-spoiler`) | 처음 `open=false` · summary `미국판 vs 한국판 1위 비교 (정답 확인 후 열기)` · 상단 출처 `출처: GenRank.com · 측정 주: 2026-11-29 / 2026-12-20` 보임 → 정답 공개 시 `open=true` 자동 열림 · summary `(정답 공개됨)` · 순위 6줄 |
| 정답 고르기 (`sunscreens`) | `정답` 스탬프 · 오답 클래스 없음 |
| 스크립트 가리기 / 보기 · 속도 0.8× | 클래스 토글 · `aria-pressed=true` |
| 홈 복귀 | 복습 목록에 틀린 문장 1건 · `복습 목록 복사` → `틀린 문장 1개를 복사했습니다.` |
| 오늘 3문제 완료 상태 | 완료 카드·`다음 3문제 열기` 노출 · 클릭 시 새 3문제(`value-smartphones-price` …) |
| 전체 60문제 | `60문제 중 60문제` → `coffee` 검색 `4문제` → `B1` 필터 `11문제` |
| 자료 상태 안내 | [다시 시도] 클릭 → 스피너·비활성 → 1.4초 뒤 `여전히 응답이 없습니다. 느린 연결에서는…` · 버튼 복원 |
| JS 꺼짐 (no-JS) | `h1`·대본 2줄·발췌 5편·정답 `<details>`·`출처: GenRank.com`·GenRank 링크 14개 모두 첫 HTML에 존재 · `#clips-spoiler` `open=false`(본문 2,471자) · `#coda-spoiler` `open=false`(순위 6줄·링크 14개) 유지(클릭으로 열림) |

### 스포일러 전수 감사 (`docs/spoiler-audit.md` · `scripts/audit_spoiler.py`)

| 단계 | 대표 발췌 빈칸 밖 | AI 6곳 발췌(details 밖) | 코다(details 밖) | clips-spoiler 접힘 | coda-spoiler 접힘 | 코다 출처 줄 노출 | 키 접두사 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 수정 전 (`spoiler-audit-before.json`) | 6 / 60 | — | — | 0 / 60 | — | — | 0 |
| 1차 수정 후·코다 전 (`spoiler-audit-coda-before.json`) | 0 / 60 | 0 / 60 | 26 / 60 | 60 / 60 | 0 / 60 | 0 / 60 | 0 |
| **최종** (`spoiler-audit.json`) | **0 / 60** | **0 / 60** | **0 / 60** | **60 / 60** | **60 / 60** | 60 / 60 | 0 |

- 수정 전 대표 발췌 실제 누출 6건: `coffee-brands`(La Colombe), `soft-drinks-people-cutting-back-sugar`(La Croix↔LaCroix), `milk-dairy-brands`(Maple Hill Creamery), `almond-milk-brands`(Almond Breeze — 빈칸이 엉뚱한 문장에 있음), `value-smartphones-price`(Samsung’s), `video-streaming-apps`(Netflix).
- 대표 발췌: 문장 **전체**에서 정답 문자열(대소문자 무시, 공백 0~1칸 허용)을 모두 `span.blank` 로 가림 (`#script-blank` 1개 + `.blank-extra` — 3문제). 정답 선택 시 모두 동시에 노란 형광.
- AI 6곳 발췌(정답이 나오는 26문제 포함): `<details class="clips-spoiler" id="clips-spoiler">` 기본 접힘 안에만 있음. 정답 공개 시 자동 열림.
- 코다(순위표에 정답이 있는 26문제): `<details class="coda-spoiler" id="coda-spoiler">` 기본 접힘 · summary `미국판 vs 한국판 1위 비교 (정답 확인 후 열기)` · 정답 공개 시 자동 열림. `출처: GenRank.com · 측정 주: 2026-11-29 / 2026-12-20` 줄은 `.coda-source` 로 **접혀 있을 때도 보임** · 순위 줄·GenRank 링크·`coda-note` 는 details 안에 그대로(60/60).
- no-JS Chromium 60쪽: 두 details 모두 60/60 기본 접힘 · 60/60 클릭으로 열림 · 3중 누출 0/60 · 코다 출처 60/60 노출.
- 참고: 브리프의 `20/60` 은 "정답이 2번째 이후 문장에 있다"만 본 과다 집계로 15건이 오탐(정답 문장 자체가 빈칸 처리된 줄)이었고, 실제 빈칸 밖 누출은 6건이었음.

### 스크린샷 (`work/they-said-app/docs/`)

- 뷰포트(README 삽입): `view-home-390.png` · `view-question-390.png` · `view-question-answered-390.png` · `view-library-390.png` · `view-category-390.png` · `view-edition-390.png` · `view-offline-390.png`
- 스포일러 수정 검수(coffee-brands 01·02번 줄): `view-question-coffee-fixed-390.png` (정답 전 — 두 빈칸 모두 가림) · `view-question-coffee-answered-fixed-390.png` (정답 후 — 두 빈칸 동시 노란 형광)
- 전폭(full-page): `screen-home-320.png` · `screen-home-390.png` · `screen-home-1280.png` · `screen-question-320.png` · `screen-question-390.png` · `screen-question-1280.png` · `screen-library-390.png` · `screen-category-390.png` · `screen-edition-390.png` · `screen-about-390.png` · `screen-offline-390.png`

---

## ⑥ 출처: GenRank.com · AI 도구 사용 범위 고지

- **출처: GenRank.com** — 미국판 2026년 12월 에디션(**2026-11-29 회차 · 월간** · 방법론 v5.1)과 한국판 **2026-12-20 주간**(방법론 v7.2). 답변은 AI가 생성한 원문이며 GenRank.com의 의견이나 **품질·판매 순위가 아닙니다**. 미국판과 한국판은 서로 다른 지수이며, 코다는 같은 카테고리의 카테고리 순위를 나란히 보여 줄 뿐 질문별 한국어 답변 대조가 아닙니다. They said는 GenRank.com과 별개의 도구로 보증·제휴 관계가 없습니다.
- **AI 도구 사용 범위** — 기획 정리·코드 작성 보조·문장 검수·테스트 스크립트 작성에 AI 도구의 도움을 받았습니다. 음성은 사용자의 브라우저에 내장된 영어 음성 합성(Web Speech API, en-US)만 사용하며 사람 목소리를 복제하지 않습니다. 문장 발췌·난이도·뜻풀이는 외부 AI 호출이 아니라 `derive_dataset.py` 의 **규칙 기반 계산**입니다(자체 계산, 출처: GenRank.com).
- **외부 데이터** — 없음. 모든 질문·순위·발췌·인용 메타데이터는 GenRank.com API v2 응답에서 나왔습니다.
- **개인정보** — 로그인·광고·분석 도구·쿠키 없음. 오늘 푼 문제·틀린 문장은 기기 localStorage에만 저장됩니다.

---

## 알려진 한계 · 확인 필요 (정직한 기록)

1. **오디오는 헤드리스 측정 환경에서 소리까지 검증하지 못했습니다.** Chromium headless에는 영어 음성 엔진이 없어(`speechSynthesis.getVoices()` = `[]`) 모든 발화가 `synthesis-failed` 로 끝납니다. 확인한 것: Web Speech API 호출 경로, [듣기] 시 대본 가리기·버튼 상태 전환, 실패 시 대본 복원+안내 문구, 콘솔 예외 0건. 확인하지 못한 것: 실제 영어 발음·속도 0.8×/1.0× 청감, iOS Safari·Android Chrome·데스크톱 Chrome에서의 목소리 품질. → 실기기 확인 1회 필요(아이폰 Safari 권장).
2. **발췌 커버리지**: 60질문 × 6모델 = 360개 답변 중 **284편**만 발췌했습니다. 91개 답변이 마크다운 표 위주라 2~4문장 산문 발췌가 어려워 빠졌고, 일부 답변은 산문 구간만 폴백으로 발췌했습니다. 빠진 곳은 문제 페이지에 `N편 / 6곳` 으로 표시됩니다.
3. **퀴즈 정답 정의**: 정답은 "이 발췌에서 AI가 가장 먼저 언급한 이름"입니다. 응답의 `entities` 1번과 표기가 조금 다른 경우(예: `Apple AirPods Pro 3` ↔ 본문 `Apple AirPods Pro`)가 있고, 보기 문구는 괄호 수식어를 뺀 표시 이름입니다(`scripts/derive_dataset.py::display_name`). 60문제 전수 자동 검증(정답∈보기·보기 3개·정답 문자 분포) 통과.
4. **자동 갱신(`.github/workflows/refresh-data.yml`)은 아직 실제 키로 한 번도 돌려 보지 못했습니다.** 2026-12-26 기준 이번 달 한도가 9,891 / 10,000(잔여 109)이라 새 회차 전체 수집(약 151건)을 이번 달에 실행할 수 없었습니다. 확인한 것: 워크플로 YAML 문법, 키가 없을 때의 안전 종료 경로(API 호출·재빌드·커밋 없음), `fetch_genrank.py weeks` 의 `/runs` 응답 형식(캐시 `runs_en.json` · `runs_ko.json` 과 동일), 로컬 `derive_dataset.py` 재실행이 기존 dataset 과 동일함(빌드 97쪽 동일). 확인하지 못한 것: 실제 새 회차를 받아 커밋·배포까지 이어지는 경로 — 2026-12-28(월) 12:00 KST 첫 정기 실행 또는 `workflow_dispatch` 로 확인합니다. **일요일(KST)은 한도가 10/분·100/일이므로 갱신 작업을 월요일 12:00 KST에 둡니다.**
5. **`SITE_URL` 기본값**은 GitHub Pages 서브패스 `https://dudgy0204-cyber.github.io/they-said` 입니다. 다른 도메인(예: Vercel)에 올릴 때는 `SITE_URL=… python3 scripts/build.py` 로 다시 빌드하면 canonical·og:url·sitemap이 그 도메인으로 맞춰집니다.
6. **디자인 폰트**는 웹폰트 없이 기기 내장 세리프(영문 `Iowan Old Style`/`Palatino`/`Georgia`, 한글 시스템 산세리프)만 사용합니다. 기기에 따라 영문 세리프 모양이 조금 다를 수 있습니다.
7. **정답 표기와 원문 표기가 다른 13문제**: 보기 정답(예: `Nongshim Shin Black`)이 대표 발췌 원문(`Nongshim Shin Ramyun Black`)에 문자열 그대로는 없어, 빈칸을 토큰 부분 일치(`Nongshim Shin`)로 만들고 공개 시 정답 표기로 채웁니다. 이 13문제는 빈칸 밖에 정답 문자열이 0건임을 감사로 확인했지만, 같은 브랜드 토큰이 다른 문장에 다시 나오는 경우(예: `vacuum-cleaners-overall` 의 `Shark PowerDetect Cordless`)까지 토큰 단위로 가리지는 않습니다. 정답 표기를 원문 표기와 맞추는 데이터 개선이 다음 단계입니다.

## 배포 완료 — 남은 확인 사항

0. **배포 완료(2026-12-26)**: GitHub 공개 저장소 <https://github.com/dudgy0204-cyber/they-said> · GitHub Pages <https://dudgy0204-cyber.github.io/they-said/> (Settings → Pages → Source: GitHub Actions, `pages.yml` 이 감사 게이트 통과 후 `dist/` 를 배포). `/they-said/` 서브패스 실측: HTTP 200 · 콘솔 오류 0 · 문제 1개(coffee-brands) 빈칸 2곳 · `clips-spoiler`/`coda-spoiler` 기본 접힘 → 정답 C 클릭 시 동시 공개 확인.
1. **자동 갱신**: `.github/workflows/refresh-data.yml` 추가(v3) — 월요일 03:00 UTC(월요일 12:00 KST) + `workflow_dispatch`. 저장소 Settings → Secrets and variables → Actions 에 **`GENRANK_API_KEY` Secret 등록만 하면** 작동합니다(미등록이면 기존 자료 유지 + 안내 로그). v2(2026-12-26) 제출 당시에는 없던 장치입니다.
2. **공모전 제출(genrank.com)**: 배포 URL·GitHub URL·시연 영상 URL·설명 입력 및 최종 제출 — 제출 화면 확인 후 진행.
3. **YouTube 시연 영상(30~60초)·소개 글 3곳**: 업로드·게시는 사용자 확인 후. 영상에도 `출처: GenRank.com` 과 질문 페이지 주소 표기.
4. **실기기 음성 확인**: 아이폰 Safari에서 1문제 재생해 영어 음성이 나오는지 확인(헤드리스에서 미검증).
5. **확산(인기상) 일정**: 1/4~1/8 사이 영상·소개 글 공개, 인기상 집계 2027-01-15 18:00.
