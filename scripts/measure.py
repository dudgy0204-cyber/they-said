#!/usr/bin/env python3
"""They said — Playwright 실측: 모바일 폭(320/360/390/430)·데스크톱 가로 넘침, 콘솔 오류, 터치 타깃, 상호작용, 스크린샷.

사용:  LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/measure.py
출력:  docs/mobile-measure.json · docs/mobile-measure.md · docs/screen-*.png
"""
import functools
import http.server
import json
import os
import socketserver
import sys
import threading
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
DOCS = ROOT / "docs"
KST = timezone(timedelta(hours=9))

WIDTHS = [320, 360, 390, 430]
DESKTOP = 1280
PAGES = [
    ("home", "/index.html"),
    ("library", "/library/index.html"),
    ("edition", "/w/2026-12/index.html"),
    ("predict", "/predict/index.html"),
    ("about", "/about/index.html"),
    ("offline", "/offline/index.html"),
    ("question-sunscreens", "/q/sunscreens/index.html"),
    ("question-coffee", "/q/coffee-brands/index.html"),
    ("question-running", "/q/running-shoes-beginners/index.html"),
    ("category", "/c/products-electronics-peripherals/index.html"),
    ("notfound", "/404.html"),
]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, srv.server_address[1]


MEASURE_JS = r"""
() => {
  const doc = document.documentElement;
  const vw = window.innerWidth;
  const sw = Math.max(doc.scrollWidth, document.body ? document.body.scrollWidth : 0);
  // 넘침 유발 요소 찾기
  const over = [];
  document.querySelectorAll('body *').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && (r.right > vw + 1 || r.left < -1)) {
      const cs = getComputedStyle(el);
      if (cs.position !== 'fixed' && cs.display !== 'none' && cs.visibility !== 'hidden') {
        over.push(el.tagName.toLowerCase() + (el.className ? '.' + String(el.className).split(' ')[0] : '') + ' right=' + Math.round(r.right));
      }
    }
  });
  // 터치 타깃: 보이는 버튼·링크·요약·입력 중 높이 44px 미만
  const targets = [];
  const small = [];
  document.querySelectorAll('a[href], button, summary, input, [role="button"]').forEach(el => {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    if (r.width === 0 || r.height === 0 || cs.visibility === 'hidden' || cs.display === 'none') return;
    targets.push(r);
    const inlineInText = el.tagName === 'A' && el.closest('p, .tiny, .coda-note, .rank-meta, .clip-quote, .small, .lede');
    if ((r.height < 44 || r.width < 44) && !inlineInText) {
      small.push({tag: el.tagName.toLowerCase(), text: (el.textContent || '').trim().slice(0, 30), w: Math.round(r.width), h: Math.round(r.height)});
    }
  });
  const main = document.querySelector('main');
  const h1 = document.querySelector('h1');
  return {
    innerWidth: vw, scrollWidth: sw, overflow: Math.max(0, sw - vw),
    overflowEls: over.slice(0, 8),
    targets: targets.length, smallTargets: small.slice(0, 12), smallCount: small.length,
    title: document.title,
    h1: h1 ? h1.textContent.trim().slice(0, 80) : '',
    hasSource: document.body.innerText.includes('출처: GenRank.com'),
    bodyTextLen: main ? main.innerText.length : document.body.innerText.length,
  };
}
"""


def main():
    DOCS.mkdir(exist_ok=True)
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}"
    results = {"generated_at": datetime.now(KST).isoformat(timespec="seconds"), "base": "local static server (dist/)",
               "widths": {}, "interactions": {}, "console_errors": []}

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        # ── 1) 폭별 실측 ──
        for w in WIDTHS + [DESKTOP]:
            ctx = browser.new_context(viewport={"width": w, "height": 800 if w == DESKTOP else 780},
                                      device_scale_factor=2 if w != DESKTOP else 1,
                                      is_mobile=(w != DESKTOP), has_touch=(w != DESKTOP))
            page = ctx.new_page()
            errs = []
            page.on("console", lambda m, errs=errs, w=w: errs.append({"width": w, "type": m.type, "text": m.text[:300]}) if m.type == "error" else None)
            page.on("pageerror", lambda ex, errs=errs, w=w: errs.append({"width": w, "type": "pageerror", "text": str(ex)[:300]}))
            rows = []
            for name, path in PAGES:
                page.goto(base + path, wait_until="load")
                page.wait_for_timeout(150)
                m = page.evaluate(MEASURE_JS)
                m["page"] = name
                m["path"] = path
                rows.append(m)
            max_overflow = max(r["overflow"] for r in rows)
            small_total = sum(r["smallCount"] for r in rows)
            results["widths"][str(w)] = {
                "pages": len(rows), "max_overflow_px": max_overflow,
                "all_no_overflow": all(r["overflow"] == 0 for r in rows),
                "small_targets_total": small_total,
                "small_targets_sample": [dict(page=r["page"], **s) for r in rows for s in r["smallTargets"]][:20],
                "console_errors": len(errs),
                "rows": [{k: r[k] for k in ("page", "path", "innerWidth", "scrollWidth", "overflow", "overflowEls", "targets", "smallCount", "title", "h1", "hasSource", "bodyTextLen")} for r in rows],
            }
            results["console_errors"].extend(errs)
            ctx.close()

        # ── 2) 상호작용 (390px) ──
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        ierrs = []
        page.on("console", lambda m: ierrs.append({"type": m.type, "text": m.text[:300]}) if m.type == "error" else None)
        page.on("pageerror", lambda ex: ierrs.append({"type": "pageerror", "text": str(ex)[:300]}))
        inter = {}

        # 홈: 오늘의 3문제 · 주제 칩 · 듣기 버튼
        page.goto(base + "/index.html", wait_until="load")
        page.wait_for_timeout(200)
        inter["home_initial_items"] = page.locator("#today-list .today-item").count()
        inter["home_initial_slugs"] = page.eval_on_selector_all("#today-list .today-item", "els => els.map(e => e.dataset.slug)")
        inter["home_progress_initial"] = page.locator("#today-progress").inner_text()
        page.locator("#pref-theme [data-theme='food']").click()
        page.wait_for_timeout(120)
        inter["home_after_theme_food"] = page.eval_on_selector_all("#today-list .today-item", "els => els.map(e => e.dataset.slug)")
        inter["home_theme_pressed"] = page.get_attribute("#pref-theme [data-theme='food']", "aria-pressed")
        # 듣기 버튼 클릭 (헤드리스에서는 음성 장치가 없을 수 있음 — 예외 없이 상태 문구가 나오는지만 확인)
        page.locator("#today-list .js-play").first.click()
        page.wait_for_timeout(500)
        inter["home_after_play_status"] = page.locator("#home-status").inner_text()
        inter["home_speech_supported"] = page.evaluate("typeof window.speechSynthesis !== 'undefined'")
        # 오늘의 3문제 듣기 버튼
        page.locator("#today-play-all").click()
        page.wait_for_timeout(400)
        inter["home_play_all_pressed"] = page.get_attribute("#today-play-all", "aria-pressed")
        page.locator("#today-play-all").click()
        inter["home_play_all_after_stop"] = page.get_attribute("#today-play-all", "aria-pressed")
        # 전체 60문제로 돌아가기 위해 전체 주제로
        page.locator("#pref-theme [data-theme='all']").click()
        page.wait_for_timeout(100)

        # 문제 페이지: 일부러 틀리기 → 복습 저장, 대본·빈칸 확인
        qurl = base + "/q/coffee-brands/index.html"
        page.goto(qurl, wait_until="load")
        page.wait_for_timeout(200)
        correct_letter = page.evaluate("document.querySelector('.option-btn.is-correct') ? null : (JSON.parse(document.getElementById('q-data').textContent).question.quiz.correct_letter)")
        inter["coffee_correct_letter"] = correct_letter
        wrong_letter = "A" if correct_letter != "A" else "B"
        inter["coffee_script_hidden_initial"] = page.eval_on_selector("#script", "el => el.classList.contains('is-hidden')")
        inter["coffee_blank_before"] = page.eval_on_selector("#script-blank", "el => el.classList.contains('filled')")
        inter["coffee_blanks_total"] = page.locator("#script .blank").count()
        inter["coffee_extra_blanks_total"] = page.locator("#script .blank-extra").count()
        inter["coffee_clips_spoiler_present"] = page.locator("details#clips-spoiler").count()
        inter["coffee_clips_spoiler_open_initial"] = page.eval_on_selector("#clips-spoiler", "el => el.open")
        inter["coffee_clips_spoiler_summary_initial"] = page.locator("#clips-spoiler > summary").inner_text()
        inter["coffee_coda_spoiler_present"] = page.locator("details#coda-spoiler").count()
        inter["coffee_coda_spoiler_open_initial"] = page.eval_on_selector("#coda-spoiler", "el => el.open")
        inter["coffee_coda_spoiler_summary_initial"] = page.locator("#coda-spoiler > summary").inner_text()
        inter["coffee_coda_source_visible"] = page.locator(".coda .coda-source").inner_text()
        # [듣기]를 누르면 대본이 가려지고, 다시 누르면 멈춘다
        page.locator("#q-play").click()
        page.wait_for_timeout(120)
        inter["coffee_script_hidden_on_play"] = page.eval_on_selector("#script", "el => el.classList.contains('is-hidden')")
        inter["coffee_play_label_on_play"] = page.locator("#q-play-label").inner_text()
        page.locator("#q-play").click()
        page.wait_for_timeout(120)
        inter["coffee_script_toggle_after_stop"] = page.locator("#script-toggle").inner_text()
        page.locator("#script-toggle").click()
        page.wait_for_timeout(80)
        inter["coffee_script_hidden_after_manual_show"] = page.eval_on_selector("#script", "el => el.classList.contains('is-hidden')")
        page.locator(f".option-btn[data-letter='{wrong_letter}']").click()
        page.wait_for_timeout(150)
        inter["coffee_result_visible"] = not page.eval_on_selector("#quiz-result", "el => el.hidden")
        inter["coffee_result_wrong_class"] = page.eval_on_selector("#quiz-result", "el => el.classList.contains('is-wrong')")
        inter["coffee_result_text"] = page.locator("#quiz-result .result-body").inner_text()
        inter["coffee_blank_after"] = page.eval_on_selector("#script-blank", "el => [el.classList.contains('filled'), el.textContent]")
        inter["coffee_blanks_all_filled"] = page.eval_on_selector_all("#script .blank", "els => els.map(e => [e.className, e.classList.contains('filled'), e.textContent])")
        inter["coffee_clips_spoiler_open_after"] = page.eval_on_selector("#clips-spoiler", "el => el.open")
        inter["coffee_clips_spoiler_summary_after"] = page.locator("#clips-spoiler > summary").inner_text()
        inter["coffee_coda_spoiler_open_after"] = page.eval_on_selector("#coda-spoiler", "el => el.open")
        inter["coffee_coda_spoiler_summary_after"] = page.locator("#coda-spoiler > summary").inner_text()
        inter["coffee_coda_rank_items"] = page.locator("#coda-spoiler .rank-item").count()
        inter["coffee_wrong_saved"] = page.evaluate("JSON.parse(localStorage.getItem('ts:wrong') || '[]').length")
        inter["coffee_solved_saved"] = page.evaluate("Object.values(JSON.parse(localStorage.getItem('ts:solved') || '{}')).flat().filter(s => s === 'coffee-brands').length")
        inter["coffee_options_disabled"] = page.eval_on_selector_all(".option-btn", "els => els.every(b => b.disabled)")
        inter["coffee_correct_marked"] = page.eval_on_selector_all(".option-btn.is-correct", "els => els.map(b => b.dataset.letter)")
        inter["coffee_script_hidden_after"] = page.eval_on_selector("#script", "el => el.classList.contains('is-hidden')")
        # 스크립트 토글
        page.locator("#script-toggle").click()
        page.wait_for_timeout(80)
        inter["coffee_script_hidden_after_toggle"] = page.eval_on_selector("#script", "el => el.classList.contains('is-hidden')")
        # 속도 버튼
        page.locator(".speed-btn[data-rate='0.8']").click()
        page.wait_for_timeout(80)
        inter["coffee_rate_08_pressed"] = page.get_attribute(".speed-btn[data-rate='0.8']", "aria-pressed")
        # 다른 발췌 듣기 버튼 클릭 (오류 없이 상태 변경)
        page.locator(".clip-play").first.click()
        page.wait_for_timeout(250)
        inter["coffee_clip_play_status"] = page.locator("#q-status").inner_text()

        # 다른 문제: 정답 고르기
        page.goto(base + "/q/sunscreens/index.html", wait_until="load")
        page.wait_for_timeout(200)
        cl2 = page.evaluate("JSON.parse(document.getElementById('q-data').textContent).question.quiz.correct_letter")
        page.locator(f".option-btn[data-letter='{cl2}']").click()
        page.wait_for_timeout(150)
        inter["sunscreens_correct_class"] = page.eval_on_selector("#quiz-result", "el => !el.classList.contains('is-wrong')")
        inter["sunscreens_stamp"] = page.locator("#quiz-result .result-stamp").inner_text()

        # 홈으로 돌아와 진행 상황 반영 확인
        page.goto(base + "/index.html", wait_until="load")
        page.wait_for_timeout(250)
        inter["home_progress_after_solve"] = page.locator("#today-progress").inner_text()
        inter["home_review_items"] = page.locator("#review-list .clip-row .clip-quote").count()
        inter["home_review_text"] = page.locator("#review-list").inner_text()[:200]

        # 오늘의 3문제를 모두 풀면 완료 카드·다음 3문제 버튼 (localStorage로 완료 표시)
        page.evaluate("""() => {
          const data = JSON.parse(document.getElementById('ts-index').textContent);
          const today = Array.from(document.querySelectorAll('#today-list .today-item')).map(e => e.dataset.slug);
          const d = new Date(Date.now() + 9*3600*1000).toISOString().slice(0,10);
          const all = JSON.parse(localStorage.getItem('ts:solved') || '{}');
          all[d] = today; localStorage.setItem('ts:solved', JSON.stringify(all));
        }""")
        page.reload(wait_until="load")
        page.wait_for_timeout(250)
        inter["home_complete_visible"] = not page.eval_on_selector("#today-complete", "el => el.hidden")
        inter["home_next_visible"] = not page.eval_on_selector("#today-next-set", "el => el.hidden")
        before = page.eval_on_selector_all("#today-list .today-item", "els => els.map(e => e.dataset.slug)")
        page.locator("#today-next-set").click()
        page.wait_for_timeout(200)
        after = page.eval_on_selector_all("#today-list .today-item", "els => els.map(e => e.dataset.slug)")
        inter["home_next_set_changed"] = before != after
        inter["home_next_set_slugs"] = after
        inter["home_progress_after_next"] = page.locator("#today-progress").inner_text()
        # 복습 복사 버튼
        page.locator("#review-copy").click()
        page.wait_for_timeout(250)
        inter["home_review_copy_status"] = page.locator("#home-status").inner_text()

        # 전체 60문제: 검색·난이도
        page.goto(base + "/library/index.html", wait_until="load")
        page.wait_for_timeout(200)
        inter["library_count_initial"] = page.locator("#lib-count").inner_text()
        page.fill("#lib-search", "coffee")
        page.wait_for_timeout(120)
        inter["library_count_search_coffee"] = page.locator("#lib-count").inner_text()
        page.fill("#lib-search", "")
        page.locator(".lib-level[data-level='B1']").click()
        page.wait_for_timeout(120)
        inter["library_count_b1"] = page.locator("#lib-count").inner_text()
        page.locator(".lib-level[data-level='all']").click()

        # 자료 상태 안내: 다시 시도
        page.goto(base + "/offline/index.html", wait_until="load")
        page.wait_for_timeout(150)
        page.locator("#state-retry").click()
        page.wait_for_timeout(200)
        inter["offline_retry_disabled_during"] = page.eval_on_selector("#state-retry", "el => el.disabled")
        page.wait_for_timeout(1500)
        inter["offline_retry_after_text"] = page.locator("#state-log").inner_text()
        inter["offline_retry_enabled_after"] = page.eval_on_selector("#state-retry", "el => !el.disabled")

        # 자바스크립트 없이도 본문·정답이 첫 HTML에 있는지
        nojs_ctx = browser.new_context(java_script_enabled=False, viewport={"width": 390, "height": 844})
        nop = nojs_ctx.new_page()
        nop.goto(base + "/q/coffee-brands/index.html", wait_until="load")
        inter["nojs_h1"] = nop.locator("h1").inner_text()
        inter["nojs_script_lines"] = nop.locator(".script-line").count()
        inter["nojs_details_present"] = nop.locator("details.nojs-answer").count()
        inter["nojs_details_text"] = nop.locator("details.nojs-answer").inner_text()[:120]
        inter["nojs_clip_rows"] = nop.locator(".clip-row").count()
        inter["nojs_clips_spoiler_present"] = nop.locator("details#clips-spoiler").count()
        inter["nojs_clips_spoiler_open"] = nop.eval_on_selector("#clips-spoiler", "el => el.open")
        inter["nojs_clips_spoiler_text_len"] = nop.eval_on_selector("#clips-spoiler", "el => el.textContent.trim().length")
        inter["nojs_blanks"] = nop.locator("#script .blank").count()
        inter["nojs_coda_spoiler_present"] = nop.locator("details#coda-spoiler").count()
        inter["nojs_coda_spoiler_open"] = nop.eval_on_selector("#coda-spoiler", "el => el.open")
        inter["nojs_coda_details_text_len"] = nop.eval_on_selector("#coda-spoiler", "el => el.textContent.trim().length")
        inter["nojs_coda_rank_items"] = nop.locator("#coda-spoiler .rank-item").count()
        inter["nojs_has_source"] = "출처: GenRank.com" in nop.locator("body").inner_text()
        inter["nojs_coda_links"] = nop.locator(".coda a[href*='genrank.com']").count()
        nojs_ctx.close()

        results["interactions"] = inter
        results["interaction_console_errors"] = ierrs
        ctx.close()

        # ── 3) 스크린샷 ──
        shots = [
            ("screen-home-320.png", "/index.html", 320, None, True),
            ("screen-home-390.png", "/index.html", 390, None, True),
            ("screen-home-1280.png", "/index.html", 1280, 900, False),
            ("screen-question-390.png", "/q/coffee-brands/index.html", 390, None, True),
            ("screen-question-320.png", "/q/sunscreens/index.html", 320, None, True),
            ("screen-question-1280.png", "/q/coffee-brands/index.html", 1280, 900, False),
            ("screen-library-390.png", "/library/index.html", 390, 844, False),
            ("screen-category-390.png", "/c/products-electronics-peripherals/index.html", 390, None, True),
            ("screen-edition-390.png", "/w/2026-12/index.html", 390, None, True),
            ("screen-about-390.png", "/about/index.html", 390, None, True),
            ("screen-offline-390.png", "/offline/index.html", 390, None, True),
        ]
        for fname, path, w, h, full in shots:
            sctx = browser.new_context(viewport={"width": w, "height": h or 780},
                                       device_scale_factor=2 if w != 1280 else 1,
                                       is_mobile=(w != 1280), has_touch=(w != 1280))
            sp = sctx.new_page()
            sp.goto(base + path, wait_until="load")
            sp.wait_for_timeout(200)
            sp.screenshot(path=str(DOCS / fname), full_page=full)
            sctx.close()
        # 화면 첫 인상용(뷰포트) 캡처 — README에 넣는 이미지
        view_shots = [
            ("view-home-390.png", "/index.html", 390, 844),
            ("view-question-390.png", "/q/coffee-brands/index.html", 390, 844),
            ("view-library-390.png", "/library/index.html", 390, 844),
            ("view-category-390.png", "/c/products-electronics-peripherals/index.html", 390, 844),
            ("view-edition-390.png", "/w/2026-12/index.html", 390, 844),
            ("view-offline-390.png", "/offline/index.html", 390, 844),
        ]
        for fname, path, w, h in view_shots:
            sctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
            sp = sctx.new_page()
            sp.goto(base + path, wait_until="load")
            sp.wait_for_timeout(200)
            sp.screenshot(path=str(DOCS / fname), full_page=False)
            sctx.close()
        # 정답 공개 상태(오답 선택 후) 화면
        sctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        sp = sctx.new_page()
        sp.goto(base + "/q/coffee-brands/index.html", wait_until="load")
        sp.wait_for_timeout(200)
        sp.locator(".option-btn[data-letter='A']").click()
        sp.wait_for_timeout(200)
        sp.screenshot(path=str(DOCS / "view-question-answered-390.png"), full_page=False)
        sctx.close()
        # 스포일러 100% 차단 검수용: coffee-brands 대본(01·02번 줄)이 화면에 들어오게 스크롤해 정답 전·후 캡처
        sctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        sp = sctx.new_page()
        sp.goto(base + "/q/coffee-brands/index.html", wait_until="load")
        sp.wait_for_timeout(200)
        sp.eval_on_selector("#script", "el => el.scrollIntoView({block: 'start'})")
        sp.evaluate("window.scrollBy(0, -12)")
        sp.wait_for_timeout(120)
        sp.screenshot(path=str(DOCS / "view-question-coffee-fixed-390.png"), full_page=False)
        cl_fix = sp.evaluate("JSON.parse(document.getElementById('q-data').textContent).question.quiz.correct_letter")
        sp.locator(f".option-btn[data-letter='{cl_fix}']").click()
        sp.wait_for_timeout(200)
        sp.eval_on_selector("#script", "el => el.scrollIntoView({block: 'start'})")
        sp.evaluate("window.scrollBy(0, -12)")
        sp.wait_for_timeout(120)
        sp.screenshot(path=str(DOCS / "view-question-coffee-answered-fixed-390.png"), full_page=False)
        sctx.close()
        results["screenshots"] = [s[0] for s in shots] + [s[0] for s in view_shots] + ["view-question-answered-390.png", "view-question-coffee-fixed-390.png", "view-question-coffee-answered-fixed-390.png"]
        browser.close()
    srv.shutdown()

    (DOCS / "mobile-measure.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")

    # 요약 마크다운
    lines = ["# They said — 모바일 폭 실측표", "",
             f"- 측정: {results['generated_at']} KST · Playwright(Chromium headless) · 로컬 정적 서버(`dist/`)",
             f"- 페이지: 홈 · 전체 60문제 · 12월 에디션 · 안내 · 자료 상태 · 문제 3개(가장 긴 보기 포함) · 카테고리 · 404 = {len(PAGES)}개",
             "- 판정 기준: `scrollWidth <= innerWidth`(가로 넘침 0px), 콘솔 오류 0건, 버튼류 터치 타깃 44px 이상", "",
             "| 폭 | 테스트 페이지 | 최대 가로 넘침 | 넘침 0 페이지 | 콘솔 오류 | 44px 미만 컨트롤 |",
             "|---:|---:|---:|---:|---:|---:|"]
    for w, d in results["widths"].items():
        lines.append(f"| {w}px | {d['pages']} | {d['max_overflow_px']}px | {'전부 0' if d['all_no_overflow'] else '있음'} | {d['console_errors']} | {d['small_targets_total']} |")
    lines += ["", "## 폭별 페이지 상세 (320px · 390px)", "",
              "| 페이지 | 320 inner / scroll | 390 inner / scroll | 430 inner / scroll | 본문 글자 수(390) | 출처 표기 |",
              "|---|---:|---:|---:|---:|---|"]
    by_page = {}
    for w in ["320", "390", "430"]:
        for r in results["widths"][w]["rows"]:
            by_page.setdefault(r["page"], {})[w] = r
    for name, _ in PAGES:
        r = by_page[name]
        lines.append(f"| {name} | {r['320']['innerWidth']} / {r['320']['scrollWidth']} | {r['390']['innerWidth']} / {r['390']['scrollWidth']} | {r['430']['innerWidth']} / {r['430']['scrollWidth']} | {r['390']['bodyTextLen']} | {'예' if r['390']['hasSource'] else '아니오'} |")
    lines += ["", "## 상호작용 확인 (390px · 콘솔 오류 " + str(len(results["interaction_console_errors"])) + "건)", ""]
    for k, v in results["interactions"].items():
        lines.append(f"- `{k}`: {v}")
    lines += ["", "## 스크린샷", ""] + [f"- `docs/{s}`" for s in results["screenshots"]]
    (DOCS / "mobile-measure.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("max overflow:", {w: d["max_overflow_px"] for w, d in results["widths"].items()})
    print("small targets:", {w: d["small_targets_total"] for w, d in results["widths"].items()})
    print("console errors:", len(results["console_errors"]), "| interaction errors:", len(results["interaction_console_errors"]))
    print("interaction keys:", len(results["interactions"]))


if __name__ == "__main__":
    main()
