#!/usr/bin/env python3
"""They said — 스포일러 전수 감사 (60개 문제 페이지).

[기본 검사 · dist/q/<slug>/index.html 60쪽 전수]
  1) 대표 발췌(.script-lines) 빈칸 밖 텍스트에 정답(answer)이 남아 있지 않음 → 0 / 60
     - 빈칸(span.blank) 안의 글자는 '가려진 글자'이므로 제외하고, 빈칸 밖 텍스트만 검사.
     - 정답 대소문자 무시 정확 일치(토큰 사이 공백만 0~1칸 허용: La Croix ↔ LaCroix).
  2) 대표 발췌 빈칸: #script-blank 1개 + .blank-extra N개(정답의 추가 등장) — 모든 빈칸에 data-answer.
  3) 하단 'AI 6곳 발췌': <details class="clips-spoiler" id="clips-spoiler"> 가 open 속성 없이
     기본 접힘(60/60) + 발췌 본문(<li class="clip-row"> 전부)이 HTML에 그대로 있음(no-JS 보존, 60/60).
  4) 프로젝트 전체(텍스트 파일)에서 API 키 접두사(grk + 밑줄) 0건.
[--playwright] JS를 끈 Chromium에서 60쪽을 실제로 열어
  - details#clips-spoiler 가 닫힌 상태로 보이고(open=false), <summary> 클릭으로 열리는지
  - 대본에 정답이 빈칸 밖으로 보이지 않는지 (innerText 기준)
확인한다.

사용:  python3 scripts/audit_spoiler.py [--out docs/spoiler-audit.json] [--label after] [--playwright]
"""
import argparse
import functools
import html as html_mod
import http.server
import json
import re
import socketserver
import sys
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
DOCS = ROOT / "docs"
DATA_FILE = ROOT / "data" / "they-said" / "dataset.json"
KST = timezone(timedelta(hours=9))
NEEDLE = "gr" + "k_"  # API 키 접두사 — 이 스크립트 자체가 grep 에 걸리지 않도록 조각으로 둔다


def answer_rx(answer: str):
    toks = [t for t in answer.split() if t]
    if not toks:
        return None
    return re.compile(r"\s*".join(re.escape(t) for t in toks), re.IGNORECASE)


def strip_tags(fragment: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", fragment)
    return html_mod.unescape(txt)


def collapse(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def audit_html(html: str, q: dict):
    """한 문제 페이지의 정적 HTML을 검사."""
    answer = q["quiz"]["answer"]
    rx = answer_rx(answer)
    row = {"id": q["id"], "slug": q["slug"], "answer": answer}

    m = re.search(r'<ol class="script-lines">(.*?)</ol>', html, re.S)
    script_html = m.group(1) if m else ""
    row["has_script_lines"] = bool(m)

    # 빈칸 span 수집
    blank_spans = re.findall(r'<span class="([^"]*\bblank\b[^"]*)"([^>]*)>(.*?)</span>', script_html, re.S)
    row["blanks_total"] = len(blank_spans)
    row["primary_blanks"] = len(re.findall(r'id="script-blank"', script_html))
    row["extra_blanks"] = sum(1 for cls, _attrs, _inner in blank_spans if "blank-extra" in cls.split())
    row["blanks_with_data_answer"] = sum(1 for _c, attrs, _i in blank_spans if "data-answer=" in attrs)

    # 빈칸 밖 텍스트 (빈칸 span 통째로 제거 → 태그 제거 → 엔티티 해제)
    outside_html = re.sub(r'<span class="[^"]*\bblank\b[^"]*"[^>]*>.*?</span>', " ", script_html, flags=re.S)
    outside_text = collapse(strip_tags(outside_html))
    row["script_outside_text"] = outside_text
    leaks = rx.findall(outside_text) if rx else []
    row["featured_leak_count"] = len(leaks)
    row["featured_leak_terms"] = leaks[:5]

    # 참고: 빈칸 안까지 포함한 대표 발췌 원문(=수정 전 감사의 '정답이 2번째 이후 문장' 기준 재현용)
    full_text = collapse(strip_tags(script_html))
    sents = q["clips"][q["featured"]]["sentences"]
    row["featured_answer_in_sentence2plus"] = bool(rx and any(rx.search(s) for s in sents[1:]))
    row["featured_answer_anywhere"] = bool(rx and rx.search(full_text))

    # 하단 'AI 6곳 발췌' details
    d = re.search(r'<details class="clips-spoiler" id="clips-spoiler"([^>]*)>', html)
    row["clips_spoiler_present"] = bool(d)
    if d:
        tag_attrs = d.group(1)
        row["clips_spoiler_default_closed"] = not re.search(r'(^|\s)open(\s|=|$)', tag_attrs)
        # details 본문: <details ...> ~ 마지막 </details>
        start = d.end()
        end = html.find("</details>", start)
        body = html[start:end] if end != -1 else ""
        row["clip_rows_in_details"] = len(re.findall(r'<li class="clip-row"', body))
        row["clips_expected"] = len(q["clips"])
        row["details_body_text_len"] = len(collapse(strip_tags(body)))
        # details 안에 나와 있는 정답 노출(접혀 있으므로 가려짐) — 참고 지표
        row["answer_in_details"] = bool(rx and rx.search(collapse(strip_tags(body))))
    else:
        row["clips_spoiler_default_closed"] = False
        row["clip_rows_in_details"] = 0
        row["clips_expected"] = len(q["clips"])
        row["details_body_text_len"] = 0
        row["answer_in_details"] = False

    # clips 섹션에서 details 밖(정답 전에 보이는 부분)에 정답이 있는지
    sec = re.search(r'<section class="rule-top" aria-labelledby="clips-h">(.*?)</section>', html, re.S)
    vis_html = sec.group(1) if sec else ""
    if d:
        dd = re.search(r'<details class="clips-spoiler" id="clips-spoiler".*?</details>', vis_html, re.S)
        if dd:
            vis_html = vis_html.replace(dd.group(0), " ")
    vis_text = collapse(strip_tags(vis_html))
    row["clips_visible_leak_count"] = len(rx.findall(vis_text)) if rx else 0
    row["clips_visible_has_source"] = "GenRank.com" in vis_text

    # 코다: <details class="coda-spoiler" id="coda-spoiler"> 기본 접힘 · 순위 본문 보존 · details 밖 누출
    cd = re.search(r'<details class="coda-spoiler" id="coda-spoiler"([^>]*)>', html)
    row["coda_spoiler_present"] = bool(cd)
    row["coda_spoiler_default_closed"] = False
    row["coda_ranks_in_details"] = 0
    row["coda_ranks_expected"] = len(q["coda"]["rankings_en"]) + len(q["coda"]["rankings_ko"])
    row["coda_details_text_len"] = 0
    row["coda_details_links"] = 0
    coda_sec = re.search(r'<section class="coda" aria-labelledby="coda-h">(.*?)</section>', html, re.S)
    coda_html = coda_sec.group(1) if coda_sec else ""
    if cd:
        row["coda_spoiler_default_closed"] = not re.search(r'(^|\s)open(\s|=|$)', cd.group(1))
        cstart = cd.end()
        cend = html.find("</details>", cstart)
        cbody = html[cstart:cend] if cend != -1 else ""
        row["coda_ranks_in_details"] = len(re.findall(r'<li class="rank-item"', cbody))
        row["coda_details_text_len"] = len(collapse(strip_tags(cbody)))
        row["coda_details_links"] = len(re.findall(r'href="https://www\.genrank\.com/', cbody))
        # 섹션에서 details 본문을 통째로 제거한 나머지(=접혀 있을 때 보이는 부분)
        dblock = re.search(r'<details class="coda-spoiler" id="coda-spoiler".*?</details>', coda_html, re.S)
        if dblock:
            coda_html = coda_html.replace(dblock.group(0), " ")
    coda_vis = collapse(strip_tags(coda_html))
    row["coda_visible_leak_count"] = len(rx.findall(coda_vis)) if rx else 0
    row["coda_visible_has_source"] = "출처: GenRank.com" in coda_vis and "측정 주" in coda_vis
    row["coda_visible_text"] = coda_vis[:400]
    row["answer_in_coda_rankings"] = any(
        rx.search(r["name"]) for r in q["coda"]["rankings_en"] + q["coda"]["rankings_ko"]
    ) if rx else False

    # 하단 발췌(전체)에서 정답이 나오는 문제인지 (데이터 기준: 26/60)
    row["answer_in_any_clip"] = any(rx.search(s) for c in q["clips"] for s in c["sentences"]) if rx else False
    row["answer_in_other_clip"] = any(
        rx.search(s) for i, c in enumerate(q["clips"]) if i != q["featured"] for s in c["sentences"]
    ) if rx else False

    # 전체 HTML 어디에서든 '정답이 빈칸·<details> 밖 본문 텍스트'에 노출되는지 (참고)
    return row


def audit_predict(questions):
    """예측 게임(predict/index.html) 스포일러 감사.
    - 정답·순위는 <details class="pg-reveal"> 안에만 있고 기본 접힘(no open 속성)
    - 60개 듣기 문제의 정답 이름이 details 밖 본문 텍스트에 0건(문제 정답 스포일러 0)
    """
    f = DIST / "predict" / "index.html"
    row = {"present": f.exists(), "path": "predict/index.html"}
    if not f.exists():
        row.update({"pg_stages": 0, "pg_reveals": 0, "pg_reveals_default_closed": 0,
                    "pg_options_total": 0, "quiz_answer_leaks_outside_reveal": -1,
                    "quiz_answer_leak_detail": [], "reveal_has_answer_lines": 0})
        return row
    html = f.read_text(encoding="utf-8")
    row["pg_stages"] = len(re.findall(r'class="pg-stage"', html))
    row["pg_reveals"] = len(re.findall(r'<details class="pg-reveal"', html))
    opened = re.findall(r'<details class="pg-reveal"[^>]*>', html)
    row["pg_reveals_default_closed"] = sum(1 for t in opened if not re.search(r'\sopen(\s|=|>)', t))
    row["pg_options_total"] = len(re.findall(r'class="pg-opt"', html))
    outside = re.sub(r'<details class="pg-reveal".*?</details>', " ", html, flags=re.S)
    outside_text = collapse(strip_tags(outside))
    leaks = []
    for q in questions:
        rx = answer_rx(q["quiz"]["answer"])
        if rx and rx.search(outside_text):
            leaks.append({"slug": q["slug"], "answer": q["quiz"]["answer"]})
    row["quiz_answer_leaks_outside_reveal"] = len(leaks)
    row["quiz_answer_leak_detail"] = leaks
    row["reveal_has_answer_lines"] = len(re.findall(r'정답: <strong>', html))
    return row


def grep_key_prefix():
    hits = []
    exts = {".py", ".js", ".css", ".html", ".json", ".md", ".txt", ".xml", ".yml", ".yaml",
            ".toml", ".cfg", ".ini", ".sh", ".svg"}
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        if "__pycache__" in p.parts or p.suffix.lower() not in exts:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if NEEDLE in text:
            hits.append(str(p.relative_to(ROOT)))
    return hits


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def run_playwright(questions):
    from playwright.sync_api import sync_playwright
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    out = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
            ctx = browser.new_context(java_script_enabled=False, viewport={"width": 390, "height": 844})
            page = ctx.new_page()
            for q in questions:
                rx = answer_rx(q["quiz"]["answer"])
                page.goto(f"{base}/q/{q['slug']}/index.html", wait_until="load")
                rec = {"slug": q["slug"]}
                rec["details_exists"] = page.locator("details#clips-spoiler").count() == 1
                rec["details_open_initial"] = page.eval_on_selector(
                    "details#clips-spoiler", "el => el.open"
                ) if rec["details_exists"] else None
                rec["details_text_len_initial"] = page.eval_on_selector(
                    "details#clips-spoiler", "el => el.textContent.trim().length"
                ) if rec["details_exists"] else 0
                # 빈칸 밖 innerText (no-JS: 빈칸 span 은 color:transparent 이므로 innerText엔 들어감 → textContent 대신
                # 빈칸 span 을 뺀 텍스트 노드를 직접 모은다)
                outside = page.evaluate(
                    """() => {
                        const ol = document.querySelector('.script-lines');
                        if (!ol) return '';
                        let t = '';
                        const walk = (n) => {
                            if (n.nodeType === 3) { t += n.nodeValue + ' '; return; }
                            if (n.nodeType === 1) {
                                if (n.classList && n.classList.contains('blank')) return;
                                for (const c of n.childNodes) walk(c);
                            }
                        };
                        walk(ol);
                        return t.replace(/\\s+/g, ' ').trim();
                    }"""
                )
                rec["featured_leak_in_browser"] = len(rx.findall(outside)) if rx else 0
                rec["coda_exists"] = page.locator("details#coda-spoiler").count() == 1
                rec["coda_open_initial"] = page.eval_on_selector(
                    "details#coda-spoiler", "el => el.open"
                ) if rec["coda_exists"] else None
                coda_outside = page.evaluate(
                    """() => {
                        const sec = document.querySelector('section.coda');
                        if (!sec) return '';
                        let t = '';
                        const walk = (n) => {
                            if (n.nodeType === 3) { t += n.nodeValue + ' '; return; }
                            if (n.nodeType === 1) {
                                if (n.id === 'coda-spoiler') return;
                                for (const c of n.childNodes) walk(c);
                            }
                        };
                        walk(sec);
                        return t.replace(/\\s+/g, ' ').trim();
                    }"""
                )
                rec["coda_visible_text"] = coda_outside[:300]
                rec["coda_leak_in_browser"] = len(rx.findall(coda_outside)) if rx else 0
                rec["coda_source_visible"] = ("출처: GenRank.com" in coda_outside and "측정 주" in coda_outside)
                # details 를 summary 클릭으로 열 수 있는지 (no-JS 네이티브 동작)
                if rec["details_exists"]:
                    page.locator("details#clips-spoiler > summary").click()
                    rec["details_open_after_click"] = page.eval_on_selector(
                        "details#clips-spoiler", "el => el.open"
                    )
                    rec["clip_rows_after_open"] = page.locator("details#clips-spoiler .clip-row").count()
                if rec["coda_exists"]:
                    page.locator("details#coda-spoiler > summary").click()
                    rec["coda_open_after_click"] = page.eval_on_selector(
                        "details#coda-spoiler", "el => el.open"
                    )
                    rec["coda_ranks_after_open"] = page.locator("details#coda-spoiler .rank-item").count()
                out.append(rec)
            browser.close()
    finally:
        srv.shutdown()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DOCS / "spoiler-audit.json"))
    ap.add_argument("--label", default="after")
    ap.add_argument("--playwright", action="store_true")
    args = ap.parse_args()

    ds = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    questions = ds["questions"]
    rows = []
    missing = []
    for q in questions:
        f = DIST / "q" / q["slug"] / "index.html"
        if not f.exists():
            missing.append(q["slug"])
            continue
        rows.append(audit_html(f.read_text(encoding="utf-8"), q))

    n = len(rows)
    featured_leaks = [r for r in rows if r["featured_leak_count"] > 0]
    naive_20 = [r for r in rows if r["featured_answer_in_sentence2plus"]]
    extra_pages = [r for r in rows if r["extra_blanks"] > 0]
    spoiler_present = [r for r in rows if r["clips_spoiler_present"]]
    spoiler_closed = [r for r in rows if r["clips_spoiler_present"] and r["clips_spoiler_default_closed"]]
    spoiler_content = [r for r in rows if r["clips_spoiler_present"] and r["clip_rows_in_details"] == r["clips_expected"] and r["details_body_text_len"] > 0]
    prim_ok = [r for r in rows if r["primary_blanks"] == 1 and r["blanks_with_data_answer"] == r["blanks_total"]]
    other_clip_answer = [r for r in rows if r["answer_in_other_clip"]]
    clips_visible_leaks = [r for r in rows if r["clips_visible_leak_count"] > 0]
    coda_present = [r for r in rows if r["coda_spoiler_present"]]
    coda_closed = [r for r in rows if r["coda_spoiler_present"] and r["coda_spoiler_default_closed"]]
    coda_content = [r for r in rows if r["coda_spoiler_present"] and r["coda_ranks_in_details"] == r["coda_ranks_expected"] and r["coda_details_text_len"] > 0 and r["coda_details_links"] > 0]
    coda_leaks = [r for r in rows if r["coda_visible_leak_count"] > 0]
    coda_src = [r for r in rows if r["coda_visible_has_source"]]
    coda_answer = [r for r in rows if r["answer_in_coda_rankings"]]
    clips_src = [r for r in rows if r["clips_visible_has_source"]]

    pr = audit_predict(questions)
    summary = {
        "label": args.label,
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "questions_audited": n,
        "missing_pages": missing,
        "featured_leak_pages": len(featured_leaks),
        "featured_leak_detail": [{"slug": r["slug"], "answer": r["answer"], "count": r["featured_leak_count"],
                                  "terms": r["featured_leak_terms"]} for r in featured_leaks],
        "featured_answer_in_sentence2plus_pages": len(naive_20),
        "featured_answer_in_sentence2plus_detail": [r["slug"] for r in naive_20],
        "featured_pages_with_extra_blanks": len(extra_pages),
        "featured_extra_blank_detail": [{"slug": r["slug"], "answer": r["answer"], "blanks_total": r["blanks_total"],
                                         "extra": r["extra_blanks"]} for r in extra_pages],
        "primary_blank_ok_pages": len(prim_ok),
        "clips_spoiler_present_pages": len(spoiler_present),
        "clips_spoiler_default_closed_pages": len(spoiler_closed),
        "clips_spoiler_content_preserved_pages": len(spoiler_content),
        "clips_visible_leak_pages": len(clips_visible_leaks),
        "clips_visible_has_source_pages": len(clips_src),
        "answer_in_other_clip_pages": len(other_clip_answer),
        "answer_in_other_clip_slugs": [r["slug"] for r in other_clip_answer],
        "coda_spoiler_present_pages": len(coda_present),
        "coda_spoiler_default_closed_pages": len(coda_closed),
        "coda_spoiler_content_preserved_pages": len(coda_content),
        "coda_visible_leak_pages": len(coda_leaks),
        "coda_visible_source_ok_pages": len(coda_src),
        "answer_in_coda_rankings_pages": len(coda_answer),
        "answer_in_coda_rankings_slugs": [r["slug"] for r in coda_answer],
        "coda_visible_leak_slugs": [r["slug"] for r in coda_leaks],
        "key_prefix_hits": grep_key_prefix(),
    }
    if args.playwright:
        pw = run_playwright([q for q in questions if q["slug"] not in missing])
        summary["playwright_nojs"] = {
            "pages": len(pw),
            "details_initial_closed": sum(1 for r in pw if r["details_open_initial"] is False),
            "details_open_after_click": sum(1 for r in pw if r.get("details_open_after_click") is True),
            "clip_rows_full_after_open": sum(1 for r in pw if r.get("clip_rows_after_open", 0) > 0),
            "coda_initial_closed": sum(1 for r in pw if r["coda_open_initial"] is False),
            "coda_open_after_click": sum(1 for r in pw if r.get("coda_open_after_click") is True),
            "coda_ranks_full_after_open": sum(1 for r in pw if r.get("coda_ranks_after_open", 0) > 0),
            "coda_leak_pages": sum(1 for r in pw if r["coda_leak_in_browser"] > 0),
            "coda_source_visible_pages": sum(1 for r in pw if r["coda_source_visible"]),
            "featured_leak_pages": sum(1 for r in pw if r["featured_leak_in_browser"] > 0),
            "failures": [r for r in pw if not r["details_exists"] or r["details_open_initial"] is not False
                         or r.get("details_open_after_click") is not True or r["featured_leak_in_browser"] > 0
                         or r["coda_open_initial"] is not False or r.get("coda_open_after_click") is not True
                         or r["coda_leak_in_browser"] > 0 or not r["coda_source_visible"]],
        }
    summary["predict_game"] = pr
    summary["rows"] = rows

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"[{args.label}] audited {n}/60 pages")
    print(f"  featured excerpt answer visible outside blanks : {len(featured_leaks)}/60  {[r['slug'] for r in featured_leaks]}")
    print(f"  (legacy metric) answer appears in sentence 2+  : {len(naive_20)}/60")
    print(f"  pages with .blank-extra (additional occurrences): {len(extra_pages)}/60  {[(r['slug'], r['extra_blanks']) for r in extra_pages]}")
    print(f"  #script-blank exactly one + data-answer on all : {len(prim_ok)}/60")
    print(f"  clips-spoiler present                          : {len(spoiler_present)}/60")
    print(f"  clips-spoiler default closed (no open attr)    : {len(spoiler_closed)}/60")
    print(f"  clips-spoiler content preserved (rows==clips)  : {len(spoiler_content)}/60")
    print(f"  clips section visible leak outside details     : {len(clips_visible_leaks)}/60")
    print(f"  questions whose OTHER clips mention the answer : {len(other_clip_answer)}/60")
    print(f"  coda-spoiler present                           : {len(coda_present)}/60")
    print(f"  coda-spoiler default closed (no open attr)     : {len(coda_closed)}/60")
    print(f"  coda-spoiler content preserved (ranks+links)   : {len(coda_content)}/60")
    print(f"  coda visible leak outside details              : {len(coda_leaks)}/60  {[r['slug'] for r in coda_leaks][:8]}")
    print(f"  coda visible source line kept (출처·측정 주)    : {len(coda_src)}/60")
    print(f"  questions whose coda rankings contain answer   : {len(coda_answer)}/60")
    print(f"  api-key-prefix hits (text files)               : {len(summary['key_prefix_hits'])}")
    if args.playwright:
        p = summary["playwright_nojs"]
        print(f"  [no-JS browser] details closed on load {p['details_initial_closed']}/{p['pages']} · opens on click {p['details_open_after_click']}/{p['pages']} · leak pages {p['featured_leak_pages']}")
        print(f"  [no-JS browser] coda closed on load {p['coda_initial_closed']}/{p['pages']} · opens on click {p['coda_open_after_click']}/{p['pages']} · coda leak pages {p['coda_leak_pages']} · coda source visible {p['coda_source_visible_pages']}/{p['pages']}")
    print(f"  [predict game] stages {pr['pg_stages']} · reveals closed {pr['pg_reveals_default_closed']}/{pr['pg_reveals']} · "
          f"options {pr['pg_options_total']} · quiz-answer leaks outside reveal {pr['quiz_answer_leaks_outside_reveal']} "
          f"· answer lines in reveal {pr['reveal_has_answer_lines']}")
    print("wrote", out)


if __name__ == "__main__":
    main()
