#!/usr/bin/env python3
"""They said v4 — Playwright 실측: 정적 오류 문구 0 · 인라인 GenRank 출처 · 예시 풀이 · 주간 변화 ·
동적 오류/오프라인/지연 배너 · 문제 풀이 직후 다음 1문제·오답 복습·AI 6곳 비교.

사용:  LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/verify_v4.py
출력:  docs/v4-verify.json · docs/v4-*.png
"""
import functools
import http.server
import json
import re
import socketserver
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
DOCS = ROOT / "docs"
KST = timezone(timedelta(hours=9))
FORBIDDEN_STATIC = [
    "불러오지 못", "error-banner", "data-error", "slow-banner", "offline-banner",
    "speech-banner", "오래 걸리고", "문제 목록을 불러오지", "일부 자료를", "오프라인 상태입니다",
]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def attach(page, bucket):
    page.on("console", lambda m: bucket["console_errors"].append(m.text[:300]) if m.type == "error" else None)
    page.on("pageerror", lambda e: bucket["page_errors"].append(str(e)[:300]))
    page.on("requestfailed", lambda r: bucket["request_failed"].append(r.url))
    page.on("response", lambda r: bucket["bad_responses"].append({"url": r.url, "status": r.status}) if r.status >= 400 else None)


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}"
    out = {"generated_at": datetime.now(KST).isoformat(timespec="seconds"), "base": base, "checks": {}}
    c = out["checks"]
    try:
        # ── 0) 정적 HTML 검사 ─────────────────────────────────────────
        static = {}
        for name, rel in [("home", "index.html"), ("question", "q/coffee-brands/index.html"),
                          ("library", "library/index.html"), ("predict", "predict/index.html"),
                          ("category", "c/products-food-instant/index.html"),
                          ("edition", "w/2026-12/index.html")]:
            raw = (DIST / rel).read_text(encoding="utf-8")
            hits = {t: raw.count(t) for t in FORBIDDEN_STATIC if raw.count(t)}
            cites = re.findall(r'<cite class="gr-cite"[^>]*data-genrank-source="([^"]+)"[^>]*><a href="([^"]+)"[^>]*>([^<]+)</a></cite>', raw)
            bad_cites = [x for x in cites if x[0] != x[1] or not x[0].startswith("https://www.genrank.com/")
                         or not x[2].startswith("genrank.com/")]
            static[name] = {
                "bytes": len(raw), "forbidden_hits": hits, "gr_cite": len(cites), "bad_cites": bad_cites[:5],
                "genrank_links": raw.count('href="https://www.genrank.com/'),
                "data_genrank_source": raw.count("data-genrank-source="),
            }
        home_raw = (DIST / "index.html").read_text(encoding="utf-8")
        static["home"]["today_items_static"] = home_raw.count('class="today-item"')
        static["home"]["example_preview_static"] = 'id="example-preview"' in home_raw
        static["home"]["example_answer_mark"] = "demo-fill" in home_raw
        static["home"]["weekly_update_static"] = 'id="weekly-update"' in home_raw and "2026-12-27" in home_raw
        static["home"]["fact_cards_static"] = home_raw.count('class="fact-card"')
        static["home"]["fact_rows_with_cite"] = len(re.findall(r'<li class="fact-row"[^>]*>.*?</li>', home_raw, re.S)) - len(re.findall(r'<li class="fact-row"[^>]*>(?:(?!</li>).)*?(?<!fact-row-src">출처:)</li>', home_raw, re.S))
        static["question"]["clips_spoiler_default_closed"] = bool(re.search(r'<details class="clips-spoiler" id="clips-spoiler">', (DIST / "q/coffee-brands/index.html").read_text(encoding="utf-8")))
        static["question"]["clip_compare_static"] = "clip-compare" in (DIST / "q/coffee-brands/index.html").read_text(encoding="utf-8")
        static["library"]["lib_empty_not_in_static"] = "lib-empty" not in (DIST / "library/index.html").read_text(encoding="utf-8")
        c["static"] = static

        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

            # ── 1) 홈 390 · 정상 로드 ─────────────────────────────────
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            b = {"console_errors": [], "page_errors": [], "request_failed": [], "bad_responses": []}
            attach(page, b)
            resp = page.goto(base + "/index.html", wait_until="load")
            page.wait_for_timeout(300)
            h = {"status": resp.status}
            h["today_items"] = page.locator("#today-list .today-item").count()
            h["today_texts"] = page.locator("#today-list .q-text").all_inner_texts()
            h["no_error_banner"] = page.locator("#error-banner").count() == 0
            h["no_data_error"] = page.locator("#data-error").count() == 0
            h["no_slow_banner"] = page.locator("#slow-banner").count() == 0
            h["no_offline_banner"] = page.locator("#offline-banner").count() == 0
            h["no_speech_banner"] = page.locator("#speech-banner").count() == 0
            h["example_preview_visible"] = page.locator("#example-preview").is_visible()
            h["example_preview_answer"] = page.locator("#example-preview .demo-fill").inner_text()
            h["example_preview_correct_option"] = page.locator("#example-preview .preview-options .is-correct").inner_text()
            h["weekly_visible"] = page.locator("#weekly-update").is_visible()
            h["weekly_heading"] = page.locator("#weekly-h").inner_text()
            h["weekly_rows"] = page.locator("#weekly-update .wk-row").count()
            h["weekly_cites"] = page.locator("#weekly-update .gr-cite").count()
            h["fact_cards"] = page.locator(".fact-card").count()
            h["today_cites"] = page.locator("#today-list .today-item .gr-cite").count()
            h["visible_genrank_links"] = page.locator("main a[href*='genrank.com']").count()
            h["home_overflow_px"] = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            page.screenshot(path=str(DOCS / "v4-home-top-390.png"))
            page.locator("#example-preview").screenshot(path=str(DOCS / "v4-home-example-390.png"))
            page.locator("#weekly-update").screenshot(path=str(DOCS / "v4-home-weekly-390.png"))
            page.locator("#facts").screenshot(path=str(DOCS / "v4-home-facts-390.png"))
            # 주제 칩 동작
            page.locator('#pref-theme .chip[data-theme="food"]').click()
            page.wait_for_timeout(200)
            h["chip_food_pressed"] = page.locator('#pref-theme .chip[data-theme="food"]').get_attribute("aria-pressed")
            h["chip_food_items"] = page.locator("#today-list .today-item").count()
            page.locator('#pref-theme .chip[data-theme="all"]').click()
            page.wait_for_timeout(150)
            # 오프라인 이벤트 → 동적 배너
            ctx.set_offline(True)
            page.wait_for_timeout(250)
            h["offline_banner_after_event"] = page.locator("#offline-banner").count()
            h["offline_banner_text"] = page.locator("#offline-banner").inner_text() if page.locator("#offline-banner").count() else ""
            ctx.set_offline(False)
            page.wait_for_timeout(250)
            h["offline_banner_hidden_after_online"] = (page.locator("#offline-banner").count() == 0) or (not page.locator("#offline-banner").is_visible())
            h["net"] = b
            c["home"] = h
            ctx.close()

            # ── 1-b) 데이터(JSON) 로드 실패 → 동적 data-error ─────────
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            page2 = ctx.new_page()
            b2 = {"console_errors": [], "page_errors": [], "request_failed": [], "bad_responses": []}
            attach(page2, b2)

            def break_index(route):
                r = route.fetch()
                body = r.text()
                body = re.sub(r'(<script type="application/json" id="ts-index">).*?(</script>)',
                              r'\1{broken-json\2', body, count=1, flags=re.S)
                route.fulfill(response=r, body=body)

            page2.route("**/index.html", break_index)
            page2.goto(base + "/index.html", wait_until="load")
            page2.wait_for_timeout(250)
            c["data_error_dynamic"] = {
                "exists": page2.locator("#data-error").count() == 1,
                "visible": page2.locator("#data-error").is_visible() if page2.locator("#data-error").count() else False,
                "heading": page2.locator("#data-error h3").inner_text() if page2.locator("#data-error h3").count() else "",
                "has_retry": page2.locator("#data-error a").count() >= 1,
                "net": b2,
            }
            ctx.close()

            # ── 1-c) 4초 지연 감시 → 동적 slow-banner ─────────────────
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            page3 = ctx.new_page()
            b3 = {"console_errors": [], "page_errors": [], "request_failed": [], "bad_responses": []}
            attach(page3, b3)
            page3.goto(base + "/index.html", wait_until="load")
            page3.evaluate("window.__tsReady = false")
            page3.wait_for_timeout(4300)
            c["slow_banner_dynamic"] = {
                "exists": page3.locator("#slow-banner").count() == 1,
                "visible": page3.locator("#slow-banner").is_visible() if page3.locator("#slow-banner").count() else False,
                "text": page3.locator("#slow-banner").inner_text() if page3.locator("#slow-banner").count() else "",
                "net": b3,
            }
            ctx.close()

            # ── 2) 문제 화면: 오답 → 다음 1문제·오답 복습·AI 6곳 비교 ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            bq = {"console_errors": [], "page_errors": [], "request_failed": [], "bad_responses": []}
            attach(page, bq)
            page.goto(base + "/q/coffee-brands/index.html", wait_until="load")
            page.wait_for_timeout(200)
            qdata = page.evaluate("JSON.parse(document.getElementById('q-data').textContent)")
            correct = qdata["question"]["quiz"]["correct_letter"]
            wrong = next(x for x in "ABC" if x != correct)
            q = {}
            q["overflow_px"] = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            q["no_error_banner"] = page.locator("#error-banner").count() == 0
            q["no_data_error"] = page.locator("#data-error").count() == 0
            q["clips_closed_before"] = not page.eval_on_selector("#clips-spoiler", "el => el.open")
            q["coda_closed_before"] = not page.eval_on_selector("#coda-spoiler", "el => el.open")
            q["next_actions_locked_before"] = page.get_attribute("#next-actions", "data-locked")
            q["na_next_disabled_before"] = page.get_attribute("#na-next", "aria-disabled")
            q["script_cite"] = page.locator("#script .gr-cite a").get_attribute("href")
            q["clip_rows"] = page.locator("#clips-spoiler .clip-row").count()
            q["clip_cites"] = page.locator("#clips-spoiler .clip-row .clip-source .gr-cite a").count()
            q["compare_rows"] = page.locator("#clips-spoiler .clip-compare tbody tr").count()
            q["compare_cites"] = page.locator("#clips-spoiler .clip-compare .gr-cite a").count()
            q["coda_rank_cites"] = page.locator("#coda-spoiler .rank-item .gr-cite a").count()
            # 오답 클릭
            page.locator(f".option-btn[data-letter='{wrong}']").click()
            page.wait_for_timeout(250)
            q["wrong_stamp"] = page.locator("#quiz-result .result-stamp").inner_text()
            q["result_next_visible"] = page.locator("#result-next").is_visible()
            q["result_next_href"] = page.locator("#result-next").get_attribute("href")
            q["result_review_visible_on_wrong"] = page.locator("#result-review").is_visible()
            q["clips_open_after"] = page.eval_on_selector("#clips-spoiler", "el => el.open")
            q["clips_summary_after"] = page.locator("#clips-spoiler > summary").inner_text()
            q["next_actions_locked_after"] = page.get_attribute("#next-actions", "data-locked")
            q["na_next_disabled_after"] = page.get_attribute("#na-next", "aria-disabled")
            q["wrong_saved"] = page.evaluate("JSON.parse(localStorage.getItem('ts:wrong') || '[]').map(x => x.slug)")
            q["solved"] = page.evaluate("JSON.parse(localStorage.getItem('ts:solved') || '{}')")
            page.locator("#quiz-result").scroll_into_view_if_needed()
            page.wait_for_timeout(100)
            page.screenshot(path=str(DOCS / "v4-question-wrong-390.png"))
            page.locator("#clips-spoiler").scroll_into_view_if_needed()
            page.wait_for_timeout(100)
            page.screenshot(path=str(DOCS / "v4-question-compare-390.png"))
            q["net"] = bq
            c["question_wrong"] = q
            ctx.close()

            # ── 2-b) 정답 클릭 → 정답 표시·오답 복습 숨김·다음 1문제 활성 ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            bq2 = {"console_errors": [], "page_errors": [], "request_failed": [], "bad_responses": []}
            attach(page, bq2)
            page.goto(base + "/q/coffee-brands/index.html", wait_until="load")
            page.wait_for_timeout(200)
            page.locator(f".option-btn[data-letter='{correct}']").click()
            page.wait_for_timeout(250)
            q2 = {}
            q2["stamp"] = page.locator("#quiz-result .result-stamp").inner_text()
            q2["result_next_visible"] = page.locator("#result-next").is_visible()
            q2["result_next_text"] = page.locator("#result-next").inner_text()
            q2["result_review_hidden_on_correct"] = not page.locator("#result-review").is_visible()
            q2["next_actions_locked_after"] = page.get_attribute("#next-actions", "data-locked")
            q2["na_next_enabled"] = page.get_attribute("#na-next", "aria-disabled")
            q2["na_next_href"] = page.locator("#na-next").get_attribute("href")
            q2["clips_open"] = page.eval_on_selector("#clips-spoiler", "el => el.open")
            q2["compare_visible"] = page.locator("#clips-spoiler .clip-compare").is_visible()
            q2["coda_open"] = page.eval_on_selector("#coda-spoiler", "el => el.open")
            q2["overflow_px"] = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            page.locator("#quiz-result").scroll_into_view_if_needed()
            page.wait_for_timeout(100)
            page.screenshot(path=str(DOCS / "v4-question-correct-390.png"))
            q2["net"] = bq2
            c["question_correct"] = q2
            ctx.close()

            # ── 3) 라면 카테고리: 이번 주 새 순위 미리보기 ─────────────
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            bc = {"console_errors": [], "page_errors": [], "request_failed": [], "bad_responses": []}
            attach(page, bc)
            page.goto(base + "/c/products-food-instant/index.html", wait_until="load")
            page.wait_for_timeout(200)
            cat = {}
            cat["weekly_cat_visible"] = page.locator(".weekly-cat").is_visible()
            cat["weekly_cat_rank_rows"] = page.locator(".weekly-cat .rank-item").count()
            cat["weekly_cat_text"] = page.locator(".weekly-cat").inner_text()[:300]
            cat["rank_cites"] = page.locator(".rank-list .rank-item .gr-cite a").count()
            cat["q_cites"] = page.locator(".q-link-list .q-src .gr-cite a").count()
            cat["overflow_px"] = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            page.locator(".weekly-cat").scroll_into_view_if_needed()
            page.wait_for_timeout(100)
            page.screenshot(path=str(DOCS / "v4-category-390.png"))
            cat["net"] = bc
            c["category"] = cat
            ctx.close()

            # ── 4) 전체 60문제: 빈 결과 동적 카드 + 초기화 ─────────────
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            bl = {"console_errors": [], "page_errors": [], "request_failed": [], "bad_responses": []}
            attach(page, bl)
            page.goto(base + "/library/index.html", wait_until="load")
            page.wait_for_timeout(200)
            lib = {}
            lib["initial_count"] = page.locator("#lib-count").inner_text()
            lib["no_empty_before"] = page.locator("#lib-empty").count() == 0
            page.fill("#lib-search", "zzzzzz-no-match")
            page.wait_for_timeout(200)
            lib["empty_dynamic_exists"] = page.locator("#lib-empty").count() == 1
            lib["empty_visible"] = page.locator("#lib-empty").is_visible()
            lib["reset_button"] = page.locator("#lib-reset").count() == 1
            page.locator("#lib-reset").click()
            page.wait_for_timeout(200)
            lib["after_reset_count"] = page.locator("#lib-count").inner_text()
            lib["empty_hidden_after_reset"] = not page.locator("#lib-empty").is_visible()
            lib["net"] = bl
            c["library"] = lib
            ctx.close()

            # ── 5) 예측 게임 ──────────────────────────────────────────
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            bp = {"console_errors": [], "page_errors": [], "request_failed": [], "bad_responses": []}
            attach(page, bp)
            page.goto(base + "/predict/index.html", wait_until="load")
            page.wait_for_timeout(200)
            pr = {}
            pr["stages"] = page.locator(".pg-stage").count()
            pr["reveals_closed"] = page.eval_on_selector_all("details.pg-reveal", "els => els.filter(e => !e.open).length")
            pr["stage_cites"] = page.locator("details.pg-reveal .gr-cite a").count()
            idx = page.evaluate("""() => { const st = document.querySelectorAll('.pg-stage')[0];
                const o = Array.from(st.querySelectorAll('.pg-opt'));
                return o.findIndex(x => x.querySelector('.pg-opt-text').textContent.trim() === st.dataset.answer); }""")
            page.locator(".pg-stage").nth(0).locator(".pg-opt").nth(idx).click()
            page.wait_for_timeout(200)
            pr["reveal_open_after_click"] = page.eval_on_selector("details.pg-reveal >> nth=0", "el => el.open")
            pr["status"] = page.locator(".pg-stage >> nth=0").locator(".pg-status").inner_text()
            pr["net"] = bp
            page.screenshot(path=str(DOCS / "v4-predict-390.png"))
            c["predict"] = pr
            ctx.close()

            # ── 6) 데스크톱 1280 홈 ────────────────────────────────────
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            bd = {"console_errors": [], "page_errors": [], "request_failed": [], "bad_responses": []}
            attach(page, bd)
            page.goto(base + "/index.html", wait_until="load")
            page.wait_for_timeout(250)
            c["desktop"] = {
                "overflow_px": page.evaluate("document.documentElement.scrollWidth - window.innerWidth"),
                "example_visible": page.locator("#example-preview").is_visible(),
                "weekly_visible": page.locator("#weekly-update").is_visible(),
                "net": bd,
            }
            page.screenshot(path=str(DOCS / "v4-home-top-1280.png"))
            page.locator("#example-preview").scroll_into_view_if_needed()
            page.wait_for_timeout(100)
            page.screenshot(path=str(DOCS / "v4-home-example-1280.png"))
            page.locator("#weekly-update").scroll_into_view_if_needed()
            page.wait_for_timeout(100)
            page.screenshot(path=str(DOCS / "v4-home-weekly-1280.png"))
            ctx.close()
            browser.close()
    finally:
        srv.shutdown()

    # ── 합격 판정 ─────────────────────────────────────────────────────
    st = c["static"]
    ok = (
        all(not st[k]["forbidden_hits"] for k in ("home", "question", "library", "predict", "category", "edition"))
        and all(not st[k]["bad_cites"] for k in st if isinstance(st[k], dict))
        and st["home"]["today_items_static"] == 3
        and st["home"]["example_preview_static"] and st["home"]["example_answer_mark"]
        and st["home"]["weekly_update_static"]
        and st["question"]["clips_spoiler_default_closed"] and st["question"]["clip_compare_static"]
        and c["home"]["status"] == 200 and c["home"]["today_items"] == 3
        and c["home"]["no_error_banner"] and c["home"]["no_data_error"] and c["home"]["no_slow_banner"]
        and c["home"]["no_offline_banner"] and c["home"]["no_speech_banner"]
        and c["home"]["example_preview_visible"] and c["home"]["weekly_visible"]
        and c["home"]["today_cites"] == 3 and c["home"]["weekly_cites"] >= 3
        and c["home"]["offline_banner_after_event"] == 1 and c["home"]["offline_banner_hidden_after_online"]
        and not c["home"]["net"]["console_errors"] and not c["home"]["net"]["page_errors"]
        and not c["home"]["net"]["request_failed"] and not c["home"]["net"]["bad_responses"]
        and c["data_error_dynamic"]["exists"] and c["data_error_dynamic"]["visible"]
        and "불러오지 못했습니다" in c["data_error_dynamic"]["heading"]
        and c["slow_banner_dynamic"]["exists"] and c["slow_banner_dynamic"]["visible"]
        and not c["slow_banner_dynamic"]["net"]["console_errors"]
        and c["question_wrong"]["clips_closed_before"] and c["question_wrong"]["coda_closed_before"]
        and c["question_wrong"]["next_actions_locked_before"] == "true"
        and c["question_wrong"]["na_next_disabled_before"] == "true"
        and c["question_wrong"]["wrong_stamp"] == "아쉽습니다"
        and c["question_wrong"]["result_next_visible"] and c["question_wrong"]["result_review_visible_on_wrong"]
        and c["question_wrong"]["clips_open_after"]
        and "AI 6곳 답변 나란히 비교 (정답 공개됨)" in c["question_wrong"]["clips_summary_after"]
        and c["question_wrong"]["compare_rows"] == c["question_wrong"]["clip_rows"] and c["question_wrong"]["compare_rows"] >= 3
        and c["question_wrong"]["clip_cites"] == c["question_wrong"]["clip_rows"]
        and c["question_wrong"]["coda_rank_cites"] >= 3
        and c["question_wrong"]["next_actions_locked_after"] == "false"
        and c["question_wrong"]["na_next_disabled_after"] == "false"
        and c["question_wrong"]["wrong_saved"] == ["coffee-brands"]
        and c["question_wrong"]["script_cite"].startswith("https://www.genrank.com/")
        and not c["question_wrong"]["net"]["console_errors"] and not c["question_wrong"]["net"]["page_errors"]
        and not c["question_wrong"]["net"]["bad_responses"]
        and c["question_correct"]["stamp"] == "정답"
        and c["question_correct"]["result_next_visible"] and c["question_correct"]["result_review_hidden_on_correct"]
        and c["question_correct"]["na_next_enabled"] == "false"
        and c["question_correct"]["clips_open"] and c["question_correct"]["compare_visible"]
        and not c["question_correct"]["net"]["console_errors"] and not c["question_correct"]["net"]["page_errors"]
        and c["category"]["weekly_cat_visible"] and c["category"]["weekly_cat_rank_rows"] == 3
        and "2026-12-27" in c["category"]["weekly_cat_text"]
        and c["category"]["rank_cites"] >= 9 and c["category"]["q_cites"] >= 2
        and not c["category"]["net"]["console_errors"]
        and c["library"]["empty_dynamic_exists"] and c["library"]["empty_visible"]
        and c["library"]["reset_button"] and c["library"]["after_reset_count"] == "60문제 중 60문제"
        and c["library"]["empty_hidden_after_reset"] and not c["library"]["net"]["console_errors"]
        and c["predict"]["stages"] == 6 and c["predict"]["reveals_closed"] == 6
        and c["predict"]["reveal_open_after_click"] and "정답입니다" in c["predict"]["status"]
        and c["predict"]["stage_cites"] >= 12 and not c["predict"]["net"]["console_errors"]
        and c["desktop"]["overflow_px"] == 0 and c["desktop"]["example_visible"] and c["desktop"]["weekly_visible"]
        and not c["desktop"]["net"]["console_errors"] and not c["desktop"]["net"]["bad_responses"]
        and c["home"]["home_overflow_px"] == 0 and c["home"]["chip_food_pressed"] == "true"
        and c["question_wrong"]["overflow_px"] == 0 and c["question_correct"]["overflow_px"] == 0
        and c["category"]["overflow_px"] == 0
    )
    out["ok"] = bool(ok)
    (DOCS / "v4-verify.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "summary": {
        "static_ok": all(not st[k]["forbidden_hits"] for k in ("home", "question", "library", "predict", "category", "edition")),
        "home": {k: v for k, v in c["home"].items() if k not in ("net",)},
        "data_error": {k: v for k, v in c["data_error_dynamic"].items() if k != "net"},
        "slow_banner": {k: v for k, v in c["slow_banner_dynamic"].items() if k != "net"},
        "question_wrong": {k: v for k, v in c["question_wrong"].items() if k != "net"},
        "question_correct": {k: v for k, v in c["question_correct"].items() if k != "net"},
        "category": {k: v for k, v in c["category"].items() if k != "net"},
        "library": {k: v for k, v in c["library"].items() if k != "net"},
        "predict": {k: v for k, v in c["predict"].items() if k != "net"},
        "desktop": {k: v for k, v in c["desktop"].items() if k != "net"},
    }}, ensure_ascii=False, indent=1))
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
