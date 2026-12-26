# They said — 스포일러 전수 감사 (수정 전 → 수정 후)

- 감사 스크립트: `scripts/audit_spoiler.py` · 대상: `dist/q/<slug>/index.html` 60쪽 전수
- 기록: 수정 전 `docs/spoiler-audit-before.json` (2026-12-26T18:57:02+09:00) · 코다 수정 전 `docs/spoiler-audit-coda-before.json` (2026-12-26T19:03:57+09:00) · 최종 `docs/spoiler-audit.json` (2026-12-26T19:04:37+09:00)
- 측정 기준: 정답 문자열(대소문자 무시, 토큰 사이 공백 0~1칸 허용)이 정답 전에 보이는 텍스트에 남아 있는 문제 수.
  - 대표 발췌: `.script-lines` 에서 빈칸(`span.blank`) 안을 제외한 텍스트
  - AI 6곳 발췌: `clips-h` 섹션에서 `<details id="clips-spoiler">` 본문을 제외한 텍스트
  - 코다: `coda-h` 섹션에서 `<details id="coda-spoiler">` 본문을 제외한 텍스트

| 단계 | 대표 발췌 빈칸 밖 | AI 6곳 발췌(details 밖) | 코다(details 밖) | clips-spoiler 접힘 | coda-spoiler 접힘 | 코다 출처 줄 노출 | 키 접두사 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 수정 전 | 6 / 60 | — (details 없음) | — | 0 / 60 | — | — | 0 |
| 1차 수정 후(코다 전) | 0 / 60 | 0 / 60 | 26 / 60 | 60 / 60 | 0 / 60 | 0 / 60 | 0 |
| 최종 | **0 / 60** | **0 / 60** | **0 / 60** | **60 / 60** | **60 / 60** | 60 / 60 | 0 |

## 1차 수정 전 실제 누출 6건 (대표 발췌 빈칸 밖)

- `coffee-brands` · 정답 `La Colombe` · 빈칸 밖 등장 1회
- `soft-drinks-people-cutting-back-sugar` · 정답 `La Croix` · 빈칸 밖 등장 1회
- `milk-dairy-brands` · 정답 `Maple Hill Creamery` · 빈칸 밖 등장 1회
- `almond-milk-brands` · 정답 `Almond Breeze` · 빈칸 밖 등장 1회
- `value-smartphones-price` · 정답 `Samsung` · 빈칸 밖 등장 1회
- `video-streaming-apps` · 정답 `Netflix` · 빈칸 밖 등장 1회

## 브리프의 '20/60' 정정
- 기존 20/60은 `sentences[1:]`(2번째 이후 문장)에 정답 문자열이 등장하는지만 본 과다 집계. 20건 중 15건은 정답 문장 자체가 이미 빈칸 처리된 줄이라 오탐이었고, 빈칸 밖 실제 누출은 6건(coffee-brands, milk-dairy-brands, video-streaming-apps, almond-milk-brands, value-smartphones-price, soft-drinks-people-cutting-back-sugar)이었음.
- 수정 후 위 20문제 모두 정답이 `.blank` 안에만 있어 빈칸 밖 노출 0/60(이 레거시 지표 값 자체는 20/60 그대로).

## 최종 빈칸 구조
- 대표 발췌 빈칸: #script-blank 정확히 1개 + 모든 빈칸에 data-answer — 60/60
- 추가 등장을 전부 .blank-extra 로 가린 문제: 3/60

  - `coffee-brands` · `La Colombe` · 빈칸 2개 (추가 1개)
  - `milk-dairy-brands` · `Maple Hill Creamery` · 빈칸 2개 (추가 1개)
  - `video-streaming-apps` · `Netflix` · 빈칸 2개 (추가 1개)

## AI 6곳 발췌 · 코다 (details 스포일러)

- AI 6곳 발췌에서 정답이 나오는 문제: 26/60 → `<details class="clips-spoiler" id="clips-spoiler">` 기본 접힘 60/60 · 본문 보존(발췌 줄 수 일치) 60/60
- 코다 순위표에 정답이 있는 문제: 26/60 → `<details class="coda-spoiler" id="coda-spoiler">` 기본 접힘 60/60 · 본문 보존(순위 줄·GenRank 링크) 60/60
- 코다 상단 출처 줄(`출처: GenRank.com · 측정 주: 2026-11-29 / 2026-12-20`)이 접힌 상태에서도 보이는 문제: 60/60
- no-JS Chromium 실측: clips-spoiler 기본 접힘 60/60 · 클릭 열림 60/60 · 코다 기본 접힘 60/60 · 클릭 열림 60/60 · 빈칸 밖 누출 0/60 · 코다 누출 0/60 · 코다 출처 노출 60/60
- 키 접두사 grep: 0건

## v3 추가 감사 (2026-12-26 · 30초 예측 게임 `predict/index.html`)

- `scripts/audit_spoiler.py` 가 문제 60쪽과 함께 `dist/predict/index.html` 도 검사한다 (`docs/spoiler-audit.json` 의 `predict_game`).
- 결과: `pg-stage` 6개(3개 주제 × 2단: 미국판 → 한국판) · `details.pg-reveal` **6/6 기본 접힘** · 보기 `pg-opt` 24개 · **듣기 문제 60개의 정답 이름이 details 밖 본문 텍스트에 0건** · 정답 줄(`정답: <strong>`) 6개 모두 details 안.
- 게임 주제 3개(선케어 · 스낵 · 수면 용품)는 60문제 정답 이름과 겹치지 않는 주제만 골랐다.
- no-JS Chromium: `details.pg-reveal` 6/6 닫힘 · summary 클릭으로 열림 · 보기 24개 그대로 보임.
- 배포 게이트: `scripts/audit_gate.py` 가 위 항목(`predict_present` · `predict_stages == 6` · `predict_reveals_default_closed == 6` · `predict_quiz_answer_leaks == 0`)까지 확인한다 — `pages.yml` · `refresh-data.yml` 공용.
