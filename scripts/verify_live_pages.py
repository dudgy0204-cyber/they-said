#!/usr/bin/env python3
"""They said — GitHub Pages 라이브 URL 실측 검증.

- https://dudgy0204-cyber.github.io/they-said/ (서브패스 /they-said/) 를 실제 Chromium 으로 열어
  1) HTTP 200 · CSS/JS 로드 · 콘솔 오류 0 · 실패 요청 0
  2) 홈: 테마 칩 토글(JS 동작), 오늘의 3문제 렌더
  3) 문제 1개(coffee-brands): 정답 전 빈칸 2곳(주 빈칸 + 추가 빈칸) + clips-spoiler·coda-spoiler 기본 접힘
     → 정답 C 클릭 → 빈칸 2곳 동시 공개 + 두 스포일러 동시 공개 + 결과 '정답'
  4) 라이브 증빙 스크린샷 저장 (downloads/genrank-2027/they-said-live-*.png)

사용:  LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/verify_live_pages.py
"""
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WS = Path(__file__).resolve().parents[3]  # /workspace
OUT = WS / "downloads" / "genrank-2027"
BASE = "https://dudgy0204-cyber.github.io/they-said/"
KST = timezone(timedelta(hours=9))


def attach_log(page, bucket):
    page.on("console", lambda m: bucket["console"].append({"type": m.type, "text": m.text}) if m.type in ("error",) else None)
    page.on("pageerror", lambda e: bucket["pageerrors"].append(str(e)))
    page.on("requestfailed", lambda r: bucket["requestfailed"].append({"url": r.url, "failure": r.failure}))
    page.on("response", lambda r: bucket["bad_responses"].append({"url": r.url, "status": r.status}) if r.status >= 400 else None)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"base": BASE, "checked_at_kst": datetime.now(KST).isoformat(timespec="seconds"), "flows": {}}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR")
        ctx.add_init_script("""
          window.__copied = [];
          try {
            Object.defineProperty(navigator, 'clipboard', { value: { writeText: function (t) { window.__copied.push(t); return Promise.resolve(); } }, configurable: true });
          } catch (e) {}
        """)
        bucket = {"console": [], "pageerrors": [], "requestfailed": [], "bad_responses": []}
        page = ctx.new_page()
        attach_log(page, bucket)

        # ── 1) 홈 ──────────────────────────────────────────────
        r = page.goto(BASE, wait_until="networkidle")
        home = {"status": r.status, "url": page.url, "title": page.title()}
        home["css_bg"] = page.evaluate("getComputedStyle(document.body).backgroundColor")
        home["css_link"] = page.evaluate("(() => { const l=[...document.styleSheets].map(s=>s.href).filter(Boolean); return l; })()")
        home["today_cards"] = page.locator("#today-list .today-item").count()
        home["js_app"] = page.evaluate("typeof document.querySelector('#today-list').querySelector('.js-play') !== 'undefined' && document.querySelectorAll('#today-list .today-item').length")
        home["fact_cards"] = page.locator(".fact-card").count()
        home["contrast_cards"] = page.locator(".vs-card").count()
        home["genrank_links_visible"] = page.locator("main a[href*='genrank.com']").count()
        home["static_html_genrank_links"] = page.evaluate("fetch('./index.html').then(r => r.text()).then(t => (t.match(/href=\\\"https:\\/\\/www\\.genrank\\.com\\//g) || []).length)")
        # JS 동작 확인: 테마 칩 클릭 → aria-pressed 변경
        chip = page.locator('#pref-theme .chip[data-theme="food"]')
        chip.click()
        home["chip_after_click"] = chip.get_attribute("aria-pressed")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "they-said-live-pages.png"))
        page.screenshot(path=str(OUT / "they-said-v2-home-1280.png"))
        # 모바일 홈도 증빙
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "they-said-live-home-390.png"))
        page.screenshot(path=str(OUT / "they-said-v2-home-390.png"))
        page.set_viewport_size({"width": 1280, "height": 900})
        report["flows"]["home"] = home

        # ── 2) 문제: coffee-brands ─────────────────────────────
        qurl = BASE + "q/coffee-brands/"
        r2 = page.goto(qurl, wait_until="networkidle")
        q = {"status": r2.status, "url": page.url, "title": page.title()}
        q["blanks_total"] = page.locator("#script .blank").count()
        q["blanks_visible_before"] = page.locator("#script .blank").evaluate_all("els => els.map(e => e.textContent)")
        q["clips_spoiler_open_before"] = page.evaluate("document.getElementById('clips-spoiler').open")
        q["coda_spoiler_open_before"] = page.evaluate("document.getElementById('coda-spoiler').open")
        q["clips_list_visible_before"] = page.locator("#clips-spoiler .clip-list").is_visible()
        q["coda_versus_visible_before"] = page.locator("#coda-spoiler .coda-versus").is_visible()
        q["nojs_answer_open_before"] = page.evaluate("document.querySelector('details.nojs-answer').open")
        q["correct_letter"] = page.evaluate("JSON.parse(document.getElementById('q-data').textContent).question.quiz.correct_letter")
        q["answer"] = page.evaluate("JSON.parse(document.getElementById('q-data').textContent).question.quiz.answer")
        q["options"] = page.locator(".option-btn").evaluate_all("els => els.map(e => e.getAttribute('data-letter') + ':' + e.innerText.replace(/\\s+/g,' ').trim())")
        q["next_actions_hidden_before"] = page.eval_on_selector("#next-actions", "el => el.hidden")
        q["next_actions_visible_before"] = page.locator("#next-actions").is_visible()
        q["next_actions_locked_before"] = page.get_attribute("#next-actions", "data-locked")
        q["next_actions_disabled_before"] = page.eval_on_selector_all("#next-actions [aria-disabled='true']", "els => els.length")
        q["next_actions_lock_note_visible"] = page.locator("#na-lock").is_visible()
        page.screenshot(path=str(OUT / "they-said-live-question-before.png"))

        # 정답 C 클릭
        page.locator('.option-btn[data-letter="C"]').click()
        page.wait_for_timeout(400)
        q2 = {}
        q2["blanks_text_after"] = page.locator("#script .blank").evaluate_all("els => els.map(e => e.textContent)")
        q2["blanks_filled_after"] = page.locator("#script .blank").evaluate_all("els => els.map(e => e.classList.contains('filled'))")
        q2["clips_spoiler_open_after"] = page.evaluate("document.getElementById('clips-spoiler').open")
        q2["coda_spoiler_open_after"] = page.evaluate("document.getElementById('coda-spoiler').open")
        q2["clips_list_visible_after"] = page.locator("#clips-spoiler .clip-list").is_visible()
        q2["coda_versus_visible_after"] = page.locator("#coda-spoiler .coda-versus").is_visible()
        q2["result_visible"] = page.locator("#quiz-result").is_visible()
        q2["result_stamp"] = page.locator("#quiz-result .result-stamp").inner_text()
        q2["result_body"] = page.locator("#quiz-result .result-body").inner_text()
        q2["correct_option_class"] = page.locator('.option-btn[data-letter="C"]').get_attribute("class")
        q2["next_actions_visible_after"] = page.locator("#next-actions").is_visible()
        q2["next_actions_locked_after"] = page.get_attribute("#next-actions", "data-locked")
        q2["next_actions_disabled_after"] = page.eval_on_selector_all("#next-actions [aria-disabled='true']", "els => els.length")
        q2["next_actions_lock_note_hidden_after"] = page.eval_on_selector("#na-lock", "el => el.hidden")
        page.locator("#na-bookmark").click()
        page.wait_for_timeout(120)
        q2["bookmark_saved"] = page.evaluate("JSON.parse(localStorage.getItem('ts:saved') || '[]').map(x => x.slug)")
        page.locator("#na-copy-card").click()
        page.wait_for_timeout(150)
        copied = page.evaluate("window.__copied")
        q2["copy_has_genrank"] = bool(copied and "출처: GenRank.com https://www.genrank.com/en-us/q/coffee-brands" in copied[-1])
        q2["copy_has_answer"] = bool(copied and "La Colombe" in copied[-1])
        q2["next_actions_items"] = page.locator("#next-actions .next-item").count()
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "they-said-live-question-answered.png"))
        # 모바일 정답 후 화면 (바로 해 보기 패널이 보이게 스크롤)
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(200)
        page.locator("#next-actions").scroll_into_view_if_needed()
        page.wait_for_timeout(150)
        page.screenshot(path=str(OUT / "they-said-live-question-answered-390.png"))
        page.screenshot(path=str(OUT / "they-said-v2-answered-390.png"))
        page.set_viewport_size({"width": 1280, "height": 900})
        report["flows"]["question"] = q
        report["flows"]["question_after_answer"] = q2

        # ── 2-b) v3: 30초 예측 게임 (누가 1위라 말했을까?) ──
        pr = {}
        rp = page.goto(BASE + "predict/", wait_until="networkidle")
        pr["status"] = rp.status
        pr["rounds"] = page.locator(".pg-round").count()
        pr["stages"] = page.locator(".pg-stage").count()
        pr["options"] = page.locator(".pg-opt").count()
        pr["reveals_closed_before"] = page.eval_on_selector_all("details.pg-reveal", "els => els.filter(e => !e.open).length")
        pr["score_before"] = page.locator("#pg-score").inner_text()
        # 1단계 정답 보기를 골라 공개 확인
        idx = page.evaluate("""() => { const st = document.querySelectorAll('.pg-stage')[0];
            const o = Array.from(st.querySelectorAll('.pg-opt'));
            return o.findIndex(x => x.querySelector('.pg-opt-text').textContent.trim() === st.dataset.answer); }""")
        page.locator(".pg-stage").nth(0).locator(".pg-opt").nth(idx).click()
        page.wait_for_timeout(200)
        pr["stage0_reveal_open_after"] = page.eval_on_selector("details.pg-reveal >> nth=0", "el => el.open")
        pr["stage0_status"] = page.locator(".pg-stage >> nth=0").locator(".pg-status").inner_text()
        pr["score_after"] = page.locator("#pg-score").inner_text()
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(200)
        page.screenshot(path=str(OUT / "they-said-v3-predict-390.png"))
        page.set_viewport_size({"width": 1280, "height": 900})
        report["flows"]["predict"] = pr

        # ── 3) 다른 주요 페이지 상태 ─────────────────────────
        others = {}
        for name, path in [("library", "library/"), ("about", "about/"), ("edition", "w/2026-12/"), ("category", "c/products-food-coffee/"), ("offline", "offline/")]:
            rr = page.goto(BASE + path, wait_until="networkidle")
            others[name] = {"status": rr.status, "title": page.title(),
                            "h1": (page.locator("h1").first.inner_text() if page.locator("h1").count() else None)}
        report["flows"]["others"] = others

        # ── 4) 404 (없는 경로) ────────────────────────────────
        # 정상 페이지 검증 구간의 네트워크 기록은 404 시험 전에 스냅샷 떠 둔다.
        normal_net = {
            "console_errors": [c for c in bucket["console"] if c["type"] == "error"],
            "pageerrors": list(bucket["pageerrors"]),
            "requestfailed": list(bucket["requestfailed"]),
            "bad_responses": list(bucket["bad_responses"]),
        }
        rr = page.goto(BASE + "q/no-such-question-xyz/", wait_until="networkidle")
        nf = {"status": rr.status, "title": page.title()}
        nf["links"] = page.locator("main a").evaluate_all("els => els.map(a => a.getAttribute('href'))")
        nf["css_bg"] = page.evaluate("getComputedStyle(document.body).backgroundColor")
        report["flows"]["notfound"] = nf

        page.wait_for_timeout(200)
        report["network_normal_pages"] = normal_net
        report["network_all_including_404_test"] = bucket
        browser.close()

    report["ok"] = (
        report["flows"]["home"]["status"] == 200
        and report["flows"]["home"]["chip_after_click"] == "true"
        and report["flows"]["home"]["fact_cards"] == 5
        and report["flows"]["home"]["contrast_cards"] == 3
        and report["flows"]["home"]["static_html_genrank_links"] >= 100
        and report["flows"]["question"]["next_actions_hidden_before"] is False
        and report["flows"]["question"]["next_actions_visible_before"] is True
        and report["flows"]["question"]["next_actions_locked_before"] == "true"
        and report["flows"]["question"]["next_actions_disabled_before"] >= 4
        and report["flows"]["question_after_answer"]["next_actions_visible_after"] is True
        and report["flows"]["question_after_answer"]["next_actions_locked_after"] == "false"
        and report["flows"]["question_after_answer"]["next_actions_disabled_after"] == 0
        and report["flows"]["predict"]["status"] == 200
        and report["flows"]["predict"]["rounds"] == 3
        and report["flows"]["predict"]["stages"] == 6
        and report["flows"]["predict"]["options"] == 24
        and report["flows"]["predict"]["reveals_closed_before"] == 6
        and report["flows"]["predict"]["stage0_reveal_open_after"] is True
        and "정답입니다" in report["flows"]["predict"]["stage0_status"]
        and report["flows"]["question_after_answer"]["next_actions_items"] == 4
        and report["flows"]["question"]["blanks_total"] == 2
        and report["flows"]["question"]["clips_spoiler_open_before"] is False
        and report["flows"]["question"]["coda_spoiler_open_before"] is False
        and report["flows"]["question"]["clips_list_visible_before"] is False
        and report["flows"]["question"]["coda_versus_visible_before"] is False
        and report["flows"]["question_after_answer"]["blanks_text_after"] == ["La Colombe", "La Colombe"]
        and report["flows"]["question_after_answer"]["blanks_filled_after"] == [True, True]
        and report["flows"]["question_after_answer"]["clips_spoiler_open_after"] is True
        and report["flows"]["question_after_answer"]["coda_spoiler_open_after"] is True
        and report["flows"]["question_after_answer"]["result_stamp"] == "정답"
        and report["flows"]["question_after_answer"]["copy_has_genrank"] is True
        and report["flows"]["question_after_answer"]["copy_has_answer"] is True
        and report["flows"]["question_after_answer"]["bookmark_saved"] == ["coffee-brands"]
        and report["flows"]["notfound"]["status"] == 404
        and [l for l in report["flows"]["notfound"]["links"] if not str(l).startswith("https://www.genrank.com")] == [BASE + "index.html", BASE + "library/index.html"]
        and len(report["network_normal_pages"]["console_errors"]) == 0
        and len(report["network_normal_pages"]["pageerrors"]) == 0
        and len(report["network_normal_pages"]["requestfailed"]) == 0
        and len(report["network_normal_pages"]["bad_responses"]) == 0
    )
    (OUT / "they-said-live-verify.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
