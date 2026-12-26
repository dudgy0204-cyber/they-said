#!/usr/bin/env python3
"""They said v3 — Playwright 실측: 대조형 발견 5개 · 바로 해 보기 정적 미리보기(잠금→활성) · 30초 예측 게임.

사용:  LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/verify_v3.py
출력:  docs/v3-verify.json · docs/v3-home-390.png · docs/v3-predict-390.png ·
       docs/v3-question-preview-390.png · docs/v3-question-unlocked-390.png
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
    c = out["checks"]
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])

            # ── 1) 홈: 대조형 발견 5개 · 예측 게임 밴드 · 정적 링크 ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(str(e)[:200]))
            raw = (DIST / "index.html").read_text(encoding="utf-8")
            c["static_index_genrank_links"] = raw.count('href="https://www.genrank.com/')
            c["static_index_predict_links"] = len(re.findall(r'href="(?:\./)?predict/index\.html"', raw))
            page.goto(base + "/index.html", wait_until="load")
            page.wait_for_timeout(200)
            c["home_fact_cards"] = page.locator(".fact-card").count()
            c["home_fact_ids"] = page.eval_on_selector_all(".fact-card", "els => els.map(e => e.id)")
            c["home_fact_stats"] = page.eval_on_selector_all(".fact-stat", "els => els.map(e => e.textContent)")
            c["home_predict_band"] = page.locator("#predict").count()
            c["home_predict_cta"] = page.locator("#cta-predict").inner_text() if page.locator("#cta-predict").count() else ""
            c["home_nav_predict"] = page.locator("nav a[href='./predict/index.html']").count()
            c["home_contrast_cards"] = page.locator(".vs-card").count()
            c["home_console_errors"] = list(errs)
            page.screenshot(path=str(DOCS / "v3-home-390.png"), full_page=True)
            ctx.close()

            # ── 2) 문제 화면: '바로 해 보기' 정답 전 미리보기(잠금) → 정답 후 활성 ──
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
            c["na_visible_before_answer"] = page.locator("#next-actions").is_visible()
            c["na_hidden_attr_before"] = page.eval_on_selector("#next-actions", "el => el.hidden")
            c["na_locked_before"] = page.get_attribute("#next-actions", "data-locked")
            c["na_lock_note_visible_before"] = page.locator("#na-lock").is_visible()
            c["na_lock_note_text"] = page.locator("#na-lock").inner_text()
            c["na_disabled_controls_before"] = page.eval_on_selector_all("#next-actions [aria-disabled='true']", "els => els.length")
            c["na_items_before"] = page.eval_on_selector_all("#next-actions .next-item", "els => els.length")
            c["na_answer_not_in_static_panel"] = "La Colombe" not in page.eval_on_selector("#next-actions", "el => el.textContent")
            # 정답 전에 눌러도 잠겨 있어야 한다 (aria-disabled="true" — 강제 클릭으로 관통 시도)
            page.locator("#na-bookmark").click(force=True)
            page.wait_for_timeout(120)
            c["na_bookmark_blocked_before"] = page.evaluate("JSON.parse(localStorage.getItem('ts:saved') || '[]').length") == 0
            c["na_status_when_locked"] = page.locator("#na-copy-status").inner_text()
            page.locator("#next-actions").scroll_into_view_if_needed()
            page.wait_for_timeout(100)
            page.screenshot(path=str(DOCS / "v3-question-preview-390.png"), full_page=False)
            # 정답 클릭 → 즉시 활성
            page.locator(f".option-btn[data-letter='{correct}']").click()
            page.wait_for_timeout(200)
            c["na_locked_after"] = page.get_attribute("#next-actions", "data-locked")
            c["na_lock_note_hidden_after"] = page.eval_on_selector("#na-lock", "el => el.hidden")
            c["na_disabled_controls_after"] = page.eval_on_selector_all("#next-actions [aria-disabled='true']", "els => els.length")
            page.locator("#na-bookmark").click()
            page.wait_for_timeout(120)
            c["na_bookmark_saved_after_unlock"] = page.evaluate("JSON.parse(localStorage.getItem('ts:saved') || '[]').map(x => x.slug)")
            page.locator("#na-copy-card").click()
            page.wait_for_timeout(150)
            copied = page.evaluate("window.__copied")
            c["na_copy_has_genrank_after_unlock"] = bool(copied and "출처: GenRank.com https://www.genrank.com/en-us/q/coffee-brands" in copied[-1])
            page.locator("#na-compare").click()
            page.wait_for_timeout(300)
            c["na_compare_opens_coda_after_unlock"] = page.eval_on_selector("#coda-spoiler", "el => el.open")
            c["na_console_errors"] = list(errs)
            page.locator("#next-actions").scroll_into_view_if_needed()
            page.wait_for_timeout(100)
            page.screenshot(path=str(DOCS / "v3-question-unlocked-390.png"), full_page=False)
            ctx.close()

            # ── 3) 30초 예측 게임: 3라운드 · 6단계 · 정답 1개는 일부러 틀리기 ──
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m: errs.append(m.text[:200]) if m.type == "error" else None)
            page.on("pageerror", lambda e: errs.append(str(e)[:200]))
            page.goto(base + "/predict/index.html", wait_until="load")
            page.wait_for_timeout(200)
            c["predict_rounds"] = page.locator(".pg-round").count()
            c["predict_stages"] = page.locator(".pg-stage").count()
            c["predict_options"] = page.locator(".pg-opt").count()
            c["predict_reveals_closed_initial"] = page.eval_on_selector_all("details.pg-reveal", "els => els.filter(e => !e.open).length")
            c["predict_score_initial"] = page.locator("#pg-score").inner_text()
            c["predict_complete_hidden_initial"] = page.eval_on_selector("#pg-complete", "el => el.hidden")
            c["predict_answers"] = page.eval_on_selector_all(".pg-stage", "els => els.map(e => e.dataset.stage + ':' + e.dataset.answer)")

            def opt_index(stage_i, want_correct):
                return page.evaluate(
                    """([i, want]) => {
                        const st = document.querySelectorAll('.pg-stage')[i];
                        const opts = Array.from(st.querySelectorAll('.pg-opt'));
                        return opts.findIndex(o => (o.querySelector('.pg-opt-text').textContent.trim() === st.dataset.answer) === want);
                    }""", [stage_i, want_correct])

            # 1단계는 일부러 오답
            i0 = opt_index(0, False)
            page.locator(".pg-stage").nth(0).locator(".pg-opt").nth(i0).click()
            page.wait_for_timeout(150)
            c["predict_stage0_done"] = page.get_attribute(".pg-stage >> nth=0", "data-done")
            c["predict_stage0_reveal_open"] = page.eval_on_selector("details.pg-reveal >> nth=0", "el => el.open")
            c["predict_stage0_is_correct_count"] = page.locator(".pg-stage >> nth=0").locator(".pg-opt.is-correct").count()
            c["predict_stage0_is_wrong_count"] = page.locator(".pg-stage >> nth=0").locator(".pg-opt.is-wrong").count()
            c["predict_stage0_status"] = page.locator(".pg-stage >> nth=0").locator(".pg-status").inner_text()
            c["predict_stage0_summary"] = page.locator("details.pg-reveal >> nth=0").locator("summary").inner_text()
            # 나머지 5단계는 정답
            for si in range(1, 6):
                idx = opt_index(si, True)
                page.locator(".pg-stage").nth(si).locator(".pg-opt").nth(idx).click()
                page.wait_for_timeout(60)
            c["predict_score_final"] = page.locator("#pg-score").inner_text()
            c["predict_final_text"] = page.locator("#pg-final").inner_text()
            c["predict_complete_visible"] = page.locator("#pg-complete").is_visible()
            c["predict_all_reveals_open"] = page.eval_on_selector_all("details.pg-reveal", "els => els.filter(e => e.open).length")
            c["predict_console_errors"] = list(errs)
            page.screenshot(path=str(DOCS / "v3-predict-390.png"), full_page=True)
            ctx.close()

            # ── 4) 예측 게임: JS 꺼짐(no-JS) — details 로 풀 수 있는지 ──
            ctx = browser.new_context(java_script_enabled=False, viewport={"width": 390, "height": 844})
            page = ctx.new_page()
            page.goto(base + "/predict/index.html", wait_until="load")
            c["predict_nojs_reveals_closed"] = page.eval_on_selector_all("details.pg-reveal", "els => els.filter(e => !e.open).length")
            page.locator("details.pg-reveal >> nth=0 >> summary").click()
            c["predict_nojs_open_on_click"] = page.eval_on_selector("details.pg-reveal >> nth=0", "el => el.open")
            c["predict_nojs_options_visible"] = page.locator(".pg-opt").count()
            ctx.close()

            # ── 5) 404 · sitemap 에 예측 게임 포함 ──
            sm = (DIST / "sitemap.xml").read_text(encoding="utf-8")
            c["sitemap_has_predict"] = "/predict/" in sm
            c["sitemap_url_count"] = sm.count("<url>")
            browser.close()
    finally:
        srv.shutdown()

    (DOCS / "v3-verify.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
