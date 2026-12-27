# They said — 모바일 폭 실측표

- 측정: 2026-12-27T12:07:22+09:00 KST · Playwright(Chromium headless) · 로컬 정적 서버(`dist/`)
- 페이지: 홈 · 전체 60문제 · 12월 에디션 · 안내 · 자료 상태 · 문제 3개(가장 긴 보기 포함) · 카테고리 · 404 = 11개
- 판정 기준: `scrollWidth <= innerWidth`(가로 넘침 0px), 콘솔 오류 0건, 버튼류 터치 타깃 44px 이상

| 폭 | 테스트 페이지 | 최대 가로 넘침 | 넘침 0 페이지 | 콘솔 오류 | 44px 미만 컨트롤 |
|---:|---:|---:|---:|---:|---:|
| 320px | 11 | 0px | 전부 0 | 0 | 0 |
| 360px | 11 | 0px | 전부 0 | 0 | 0 |
| 390px | 11 | 0px | 전부 0 | 0 | 0 |
| 430px | 11 | 0px | 전부 0 | 0 | 0 |
| 1280px | 11 | 0px | 전부 0 | 0 | 0 |

## 폭별 페이지 상세 (320px · 390px)

| 페이지 | 320 inner / scroll | 390 inner / scroll | 430 inner / scroll | 본문 글자 수(390) | 출처 표기 |
|---|---:|---:|---:|---:|---|
| home | 320 / 320 | 390 / 390 | 430 / 430 | 31003 | 예 |
| library | 320 / 320 | 390 / 390 | 430 / 430 | 13133 | 예 |
| edition | 320 / 320 | 390 / 390 | 430 / 430 | 6720 | 예 |
| predict | 320 / 320 | 390 / 390 | 430 / 430 | 2671 | 예 |
| about | 320 / 320 | 390 / 390 | 430 / 430 | 5530 | 예 |
| offline | 320 / 320 | 390 / 390 | 430 / 430 | 1572 | 예 |
| question-sunscreens | 320 / 320 | 390 / 390 | 430 / 430 | 2213 | 예 |
| question-coffee | 320 / 320 | 390 / 390 | 430 / 430 | 2158 | 예 |
| question-running | 320 / 320 | 390 / 390 | 430 / 430 | 2194 | 예 |
| category | 320 / 320 | 390 / 390 | 430 / 430 | 1606 | 예 |
| notfound | 320 / 320 | 390 / 390 | 430 / 430 | 90 | 예 |

## 상호작용 확인 (390px · 콘솔 오류 0건)

- `home_initial_items`: 3
- `home_initial_slugs`: ['coffee-brands-offer-value-money', 'travel-booking-platforms-trusted', 'smartwatches-everyday-use']
- `home_progress_initial`: 오늘 3문제 중 0문제 완료
- `home_after_theme_food`: ['tea-brands', 'milk-dairy-brands', 'coffee-brands']
- `home_theme_pressed`: true
- `home_after_play_status`: 조건에 맞는 3문제를 다시 골랐습니다.
- `home_speech_supported`: True
- `home_play_all_pressed`: true
- `home_play_all_after_stop`: false
- `coffee_correct_letter`: C
- `coffee_script_hidden_initial`: False
- `coffee_blank_before`: False
- `coffee_blanks_total`: 2
- `coffee_extra_blanks_total`: 1
- `coffee_clips_spoiler_present`: 1
- `coffee_clips_spoiler_open_initial`: False
- `coffee_clips_spoiler_summary_initial`: AI 6곳 답변 나란히 비교 (정답 확인 후 열기 권장)
- `coffee_coda_spoiler_present`: 1
- `coffee_coda_spoiler_open_initial`: False
- `coffee_coda_spoiler_summary_initial`: 미국판 vs 한국판 1위 비교 (정답 확인 후 열기)
- `coffee_coda_source_visible`: 출처: GenRank.com · 측정 주: 2026-11-29 / 2026-12-20 · genrank.com/en-us/c/products-food-coffee · 측정 주 2026-11-29 회차 · genrank.com/ko-kr/c/products-food-coffee · 측정 주 2026-12-20 주간
- `coffee_script_hidden_on_play`: True
- `coffee_play_label_on_play`: 듣는 중
- `coffee_script_toggle_after_stop`: 스크립트 보기
- `coffee_script_hidden_after_manual_show`: False
- `coffee_result_visible`: True
- `coffee_result_wrong_class`: True
- `coffee_result_text`: 정답은 C. La Colombe입니다. 이 문장을 복습 목록에 담았습니다.
- `coffee_blank_after`: [True, 'La Colombe']
- `coffee_blanks_all_filled`: [['blank filled', True, 'La Colombe'], ['blank blank-extra filled', True, 'La Colombe']]
- `coffee_clips_spoiler_open_after`: True
- `coffee_clips_spoiler_summary_after`: AI 6곳 답변 나란히 비교 (정답 공개됨)
- `coffee_coda_spoiler_open_after`: True
- `coffee_coda_spoiler_summary_after`: 미국판 vs 한국판 1위 비교 (정답 공개됨)
- `coffee_coda_rank_items`: 6
- `coffee_wrong_saved`: 1
- `coffee_solved_saved`: 1
- `coffee_options_disabled`: True
- `coffee_correct_marked`: ['C']
- `coffee_script_hidden_after`: False
- `coffee_script_hidden_after_toggle`: True
- `coffee_rate_08_pressed`: true
- `coffee_clip_play_status`: 음성 목록을 불러오는 중… (Claude Haiku 5.5)
- `sunscreens_correct_class`: True
- `sunscreens_stamp`: 정답
- `home_progress_after_solve`: 오늘 3문제 중 0문제 완료
- `home_review_items`: 1
- `home_review_text`: What are the best coffee brands? 틀림

Top coffee brands vary by roast style, brewing method, and budget, with standout picks including La Colombe, Stumptown, Intelligentsia, Counter Culture, Peet’s Cof
- `home_complete_visible`: True
- `home_next_visible`: True
- `home_next_set_changed`: True
- `home_next_set_slugs`: ['hotel-chains', 'fitness-workout-apps', 'self-help-books-personal-growth']
- `home_progress_after_next`: 오늘 3문제 중 0문제 완료
- `home_review_copy_status`: 복습함 1개를 복사했습니다.
- `library_count_initial`: 60문제 중 60문제
- `library_count_search_coffee`: 60문제 중 4문제
- `library_count_b1`: 60문제 중 11문제
- `offline_retry_disabled_during`: True
- `offline_retry_after_text`: 여전히 응답이 없습니다. 느린 연결에서는 몇 초가 걸릴 수 있습니다.
- `offline_retry_enabled_after`: True
- `nojs_h1`: What are the best coffee brands?
- `nojs_script_lines`: 2
- `nojs_details_present`: 1
- `nojs_details_text`: 정답과 해설 보기 (자바스크립트 없이도)
- `nojs_clip_rows`: 5
- `nojs_clips_spoiler_present`: 1
- `nojs_clips_spoiler_open`: False
- `nojs_clips_spoiler_text_len`: 3090
- `nojs_blanks`: 2
- `nojs_coda_spoiler_present`: 1
- `nojs_coda_spoiler_open`: False
- `nojs_coda_details_text_len`: 927
- `nojs_coda_rank_items`: 6
- `nojs_has_source`: True
- `nojs_coda_links`: 16

## 스크린샷

- `docs/screen-home-320.png`
- `docs/screen-home-390.png`
- `docs/screen-home-1280.png`
- `docs/screen-question-390.png`
- `docs/screen-question-320.png`
- `docs/screen-question-1280.png`
- `docs/screen-library-390.png`
- `docs/screen-category-390.png`
- `docs/screen-edition-390.png`
- `docs/screen-about-390.png`
- `docs/screen-offline-390.png`
- `docs/view-home-390.png`
- `docs/view-question-390.png`
- `docs/view-library-390.png`
- `docs/view-category-390.png`
- `docs/view-edition-390.png`
- `docs/view-offline-390.png`
- `docs/view-question-answered-390.png`
- `docs/view-question-coffee-fixed-390.png`
- `docs/view-question-coffee-answered-fixed-390.png`
