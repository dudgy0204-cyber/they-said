#!/usr/bin/env python3
"""They said v2 — Playwright 실측: 발견 사실·대조 카드·바로 해 보기·복습함·빈 결과·상태 배너.

사용:  LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/verify_v2.py
출력:  docs/v2-verify.json · docs/v2-home-390.png · docs/v2-home-1280.png · docs/v2-answered-390.png
"""
import functools
import http.server
import json
import socketserver
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
DOCS = ROOT / "docs"
KST = timezone(timedelta(hours=9))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def main():
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}"
    out = {"generated_at": datetime.now(KST).isoformat(timespec="seconds"), "base": base, "checks": {}}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

            # ── 1) 홈: 정적 HTML의 GenRank 링크·발견 카드·대조 카드·CTA ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(str(e)[:200]))
            html_raw = (DIST / "index.html").read_text(encoding="utf-8")
            out["checks"]["static_index_genrank_links"] = html_raw.count('href="https://www.genrank.com/')
            out["checks"]["static_index_genrank_unique"] = len(set(
                __import__("re").findall(r'https://www\.genrank\.com[^"\s<]+', html_raw)))
            page.goto(base + "/index.html", wait_until="load")
            page.wait_for_timeout(200)
            out["checks"]["home_fact_cards"] = page.locator(".fact-card").count()
            out["checks"]["home_contrast_cards"] = page.locator(".vs-card").count()
            out["checks"]["home_cta_start"] = page.locator("#cta-start").inner_text()
            out["checks"]["home_cta_review"] = page.locator("#cta-review").inner_text()
            out["checks"]["home_genrank_links_visible"] = page.locator("main a[href*='genrank.com']").count()
            out["checks"]["home_fact_ids"] = page.eval_on_selector_all(".fact-card", "els => els.map(e => e.id)")
            out["checks"]["home_fact_stats"] = page.eval_on_selector_all(".fact-stat", "els => els.map(e => e.textContent)")
            out["checks"]["home_console_errors"] = list(errs)
            page.screenshot(path=str(DOCS / "v2-home-390.png"), full_page=True)
            page.screenshot(path=str(DOCS / "v2-home-viewport-390.png"), full_page=False)
            ctx.close()

            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            page.goto(base + "/index.html", wait_until="load")
            page.wait_for_timeout(200)
            page.screenshot(path=str(DOCS / "v2-home-1280.png"), full_page=False)
            page.screenshot(path=str(DOCS / "v2-home-full-1280.png"), full_page=True)
            ctx.close()

            # ── 2) 문제 풀이 → 바로 해 보기 → 복습함 담기 → 표현 카드 복사 → 비교 ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            ctx.add_init_script("""
              window.__copied = [];
              try {
                Object.defineProperty(navigator, 'clipboard', {
                  value: { writeText: function (t) { window.__copied.push(t); return Promise.resolve(); } },
                  configurable: true
                });
              } catch (e) {}
            """)
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(str(e)[:200]))
            page.goto(base + "/q/coffee-brands/index.html", wait_until="load")
            page.wait_for_timeout(200)
            q = page.evaluate("JSON.parse(document.getElementById('q-data').textContent)")
            correct = q["question"]["quiz"]["correct_letter"]
            wrong = "A" if correct != "A" else "B"
            out["checks"]["na_hidden_before_answer"] = page.eval_on_selector("#next-actions", "el => el.hidden")
            out["checks"]["na_answer_not_in_static_panel"] = "La Colombe" not in page.eval_on_selector("#next-actions", "el => el.textContent")
            page.locator(f".option-btn[data-letter='{wrong}']").click()
            page.wait_for_timeout(200)
            out["checks"]["na_visible_after_answer"] = not page.eval_on_selector("#next-actions", "el => el.hidden")
            out["checks"]["na_items"] = page.eval_on_selector_all("#next-actions .next-item", "els => els.map(e => e.innerText.replace(/\\s+/g,' ').trim().slice(0,120))")
            page.locator("#na-bookmark").click()
            page.wait_for_timeout(100)
            out["checks"]["na_bookmark_saved"] = page.evaluate("JSON.parse(localStorage.getItem('ts:saved') || '[]').map(x => x.slug)")
            out["checks"]["na_bookmark_label"] = page.locator("#na-bookmark").inner_text()
            out["checks"]["na_bookmark_pressed"] = page.get_attribute("#na-bookmark", "aria-pressed")
            out["checks"]["na_status_after_bookmark"] = page.locator("#na-copy-status").inner_text()
            page.locator("#na-copy-card").click()
            page.wait_for_timeout(150)
            copied = page.evaluate("window.__copied")
            out["checks"]["na_copy_status"] = page.locator("#na-copy-status").inner_text()
            out["checks"]["na_copy_text"] = copied[-1] if copied else ""
            out["checks"]["na_copy_has_genrank"] = bool(copied and "GenRank.com https://www.genrank.com/en-us/q/coffee-brands" in copied[-1])
            out["checks"]["na_copy_has_answer"] = bool(copied and "La Colombe" in copied[-1])
            # 비교 버튼 → 코다 열림·스크롤
            page.locator("#coda-spoiler > summary").evaluate("el => el.closest('details').open = false")
            page.locator("#na-compare").click()
            page.wait_for_timeout(400)
            out["checks"]["na_compare_opens_coda"] = page.eval_on_selector("#coda-spoiler", "el => el.open")
            out["checks"]["na_genrank_links"] = page.eval_on_selector_all("#next-actions a[href*='genrank.com']", "els => els.map(e => e.href)")
            out["checks"]["na_sibling_link"] = page.eval_on_selector_all("#next-actions .next-btns a", "els => els.map(e => [e.innerText.replace(/\\s+/g,' ').trim(), e.getAttribute('href')])")
            # 복습함에 담은 뒤 해제
            page.locator("#na-bookmark").click()
            page.wait_for_timeout(100)
            out["checks"]["na_bookmark_after_toggle_off"] = page.evaluate("JSON.parse(localStorage.getItem('ts:saved') || '[]').length")
            page.locator("#na-bookmark").click()
            page.wait_for_timeout(100)
            out["checks"]["na_console_errors"] = list(errs)
            page.screenshot(path=str(DOCS / "v2-answered-full-390.png"), full_page=True)
            page.locator("#next-actions").scroll_into_view_if_needed()
            page.wait_for_timeout(100)
            page.screenshot(path=str(DOCS / "v2-answered-390.png"), full_page=False)
            ctx.close()

            # ── 3) 전체 60문제: 복습함 필터·빈 결과·필터 초기화·level 파라미터 ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            page.goto(base + "/library/index.html", wait_until="load")
            page.evaluate("localStorage.setItem('ts:saved', JSON.stringify([{slug:'coffee-brands', text:'What are the best coffee brands?', url:'q/coffee-brands/index.html'}]))")
            page.reload(wait_until="load")
            page.wait_for_timeout(200)
            page.locator(".lib-saved").click()
            page.wait_for_timeout(120)
            out["checks"]["lib_saved_filter_count"] = page.locator("#lib-count").inner_text()
            out["checks"]["lib_saved_visible_items"] = page.eval_on_selector_all("#lib-list .q-item:not([hidden])", "els => els.map(e => e.dataset.slug)")
            page.fill("#lib-search", "zzzz")
            page.wait_for_timeout(120)
            out["checks"]["lib_empty_count"] = page.locator("#lib-count").inner_text()
            out["checks"]["lib_empty_visible"] = not page.eval_on_selector("#lib-empty", "el => el.hidden")
            page.locator("#lib-reset").click()
            page.wait_for_timeout(120)
            out["checks"]["lib_after_reset_count"] = page.locator("#lib-count").inner_text()
            out["checks"]["lib_after_reset_empty_hidden"] = page.eval_on_selector("#lib-empty", "el => el.hidden")
            out["checks"]["lib_after_reset_saved_pressed"] = page.get_attribute(".lib-saved", "aria-pressed")
            page.goto(base + "/library/index.html?level=B1", wait_until="load")
            page.wait_for_timeout(150)
            out["checks"]["lib_level_param_count"] = page.locator("#lib-count").inner_text()
            page.goto(base + "/library/index.html?saved=1", wait_until="load")
            page.wait_for_timeout(150)
            out["checks"]["lib_saved_param_count"] = page.locator("#lib-count").inner_text()
            ctx.close()

            # ── 4) 오프라인 배너 ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            page.goto(base + "/index.html", wait_until="load")
            page.wait_for_timeout(150)
            out["checks"]["offline_banner_initial_hidden"] = page.eval_on_selector("#offline-banner", "el => el.hidden")
            ctx.set_offline(True)
            page.evaluate("window.dispatchEvent(new Event('offline'))")
            page.wait_for_timeout(100)
            out["checks"]["offline_banner_shown"] = not page.eval_on_selector("#offline-banner", "el => el.hidden")
            out["checks"]["offline_banner_text"] = page.locator("#offline-banner").inner_text()
            ctx.set_offline(False)
            page.evaluate("window.dispatchEvent(new Event('online'))")
            page.wait_for_timeout(100)
            out["checks"]["offline_banner_hidden_again"] = page.eval_on_selector("#offline-banner", "el => el.hidden")
            ctx.close()

            # ── 5) 느린/실패한 로딩 감시(4초) — app.js 응답을 막아(로딩 지연·실패 재현) 4초 뒤 배너 확인 ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            page.route("**/assets/app.js", lambda route: route.abort())
            page.goto(base + "/index.html", wait_until="load")
            page.wait_for_timeout(700)
            out["checks"]["slow_banner_hidden_before_4s"] = page.eval_on_selector("#slow-banner", "el => el.hidden")
            page.wait_for_timeout(3800)
            out["checks"]["slow_banner_shown_when_app_never_ready"] = not page.eval_on_selector("#slow-banner", "el => el.hidden")
            out["checks"]["slow_banner_text"] = page.locator("#slow-banner").inner_text()
            out["checks"]["slow_banner_retry_link"] = page.eval_on_selector("#slow-banner a.btn", "el => el.getAttribute('href')")
            ctx.close()

            # ── 5-b) 정상 로딩이면 slow-banner 는 숨김 ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            page.goto(base + "/index.html", wait_until="load")
            page.wait_for_timeout(4200)
            out["checks"]["slow_banner_hidden_after_normal_ready"] = page.eval_on_selector("#slow-banner", "el => el.hidden")
            ctx.close()

            # ── 6) 자료(JSON) 로드 실패 → data-error 카드 ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            def break_index(route):
                resp = route.fetch()
                body = resp.text().replace('id="ts-index"', 'id="ts-index-broken"')
                route.fulfill(response=resp, body=body)
            page.route("**/index.html", break_index)
            page.goto(base + "/index.html", wait_until="load")
            page.wait_for_timeout(200)
            out["checks"]["data_error_visible_on_bad_json"] = not page.eval_on_selector("#data-error", "el => el.hidden")
            out["checks"]["data_error_text"] = page.locator("#data-error h3").inner_text()
            ctx.close()

            # ── 7) 음성 지연: 가짜 speechSynthesis (voices 없음, onstart 없음) ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            ctx.add_init_script("""
              function FakeUtterance(text) { this.text = text; }
              window.SpeechSynthesisUtterance = FakeUtterance;
              window.speechSynthesis = {
                getVoices: function () { return []; },
                addEventListener: function () { },
                speak: function () { },
                cancel: function () { }
              };
            """)
            page = ctx.new_page()
            page.goto(base + "/q/coffee-brands/index.html", wait_until="load")
            page.wait_for_timeout(200)
            page.locator("#q-play").click()
            page.wait_for_timeout(200)
            out["checks"]["speech_waiting_status"] = page.locator("#q-status").inner_text()
            page.wait_for_timeout(6200)
            out["checks"]["speech_slow_status"] = page.locator("#q-status").inner_text()
            out["checks"]["speech_slow_script_revealed"] = not page.eval_on_selector("#script", "el => el.classList.contains('is-hidden')")
            ctx.close()

            browser.close()
    finally:
        srv.shutdown()

    (DOCS / "v2-verify.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
