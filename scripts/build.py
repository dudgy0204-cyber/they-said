#!/usr/bin/env python3
"""They said — 정적 SSG 빌더.

입력:  data/they-said/dataset.json (+ assets/style.css, assets/app.js)
출력:  dist/  (순수 정적 HTML/CSS/JS/PNG/XML — 런타임 API 호출·키 없음)

    python3 scripts/build.py [--no-og]
환경변수 SITE_URL 로 canonical·og:url·sitemap 주소의 기준 도메인을 바꿀 수 있다.
"""
import html
import json
import os
import re
import shutil
import sys
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote, unquote

try:
    from discoveries import compute_discoveries
except ImportError:  # scripts/ 밖에서 import 할 때
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from discoveries import compute_discoveries

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "they-said" / "dataset.json"
ASSETS = ROOT / "assets"
DIST = ROOT / "dist"
SITE_URL = os.environ.get("SITE_URL", "https://dudgy0204-cyber.github.io/they-said").rstrip("/")
KST = timezone(timedelta(hours=9))
BUILD_DATE = datetime.now(KST).strftime("%Y-%m-%d")  # KST · 빌드일 기준 정적 '오늘' (자바스크립트가 실제 오늘 날짜로 다시 계산)
NO_OG = "--no-og" in sys.argv
WEEKLY_UPDATE_FILE = ROOT / "data" / "they-said" / "weekly-update.json"

CRITICAL_CSS = (
    "body{margin:0;background:#F4EFE3;color:#17150F;font-family:'Apple SD Gothic Neo','Malgun Gothic','Noto Sans KR','Noto Sans CJK KR',system-ui,sans-serif;line-height:1.65}"
    ".wrap{width:100%;max-width:760px;margin:0 auto;padding:0 18px}"
    ".masthead-name{display:block;text-align:center;font-family:'Iowan Old Style','Palatino Linotype',Palatino,Georgia,serif;font-weight:700;letter-spacing:.16em;font-size:clamp(1.9rem,8vw,2.9rem);line-height:1.1;border-top:3px double #17150F;border-bottom:1px solid #17150F;text-decoration:none;color:#17150F;padding:6px 0 8px}"
    "h1{font-family:'Iowan Old Style','Palatino Linotype',Palatino,Georgia,serif;line-height:1.22;margin:0}"
    ".hero .one-line{font-family:'Iowan Old Style','Palatino Linotype',Palatino,Georgia,serif;border-left:4px solid #B23A2A;padding-left:12px;font-weight:700;font-size:clamp(1.25rem,5.2vw,1.62rem);line-height:1.35;margin:0 0 12px}"
    "a{color:#17150F;text-underline-offset:3px}"
    ".kicker{margin:0 0 6px;font-size:.78rem;font-weight:800;letter-spacing:.1em;text-transform:uppercase;color:#B23A2A}"
)

ICON_PLAY = '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2 1l9 5-9 5z"/></svg>'
ICON_STOP = '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2 2h8v8H2z"/></svg>'


def e(s):
    return html.escape(str(s), quote=True)


def gr_visible(url):
    """GenRank.com 링크를 출처 표기용 주소로: genrank.com/en-us/c/... (한글 퍼센트 인코딩은 읽히게 되돌림)"""
    s = str(url).replace("https://www.", "").replace("http://www.", "").replace("https://", "")
    return unquote(s)


def gr_cite(url, week=None, label=None):
    """데이터 바로 옆에 붙이는 <cite> 출처 링크. href 는 실제 GenRank.com URL,
    화면에는 genrank.com/... 주소를 그대로 보여 준다(측정 주도 함께)."""
    if not url:
        return ""
    w = f' · <span class="gr-week">측정 주 {e(week)}</span>' if week else ""
    return (f'<cite class="gr-cite" data-genrank-source="{e(url)}">'
            f'<a href="{e(url)}" target="_blank" rel="noopener">{e(label or gr_visible(url))}</a></cite>{w}')


def rel(depth):
    return ("../" * depth) if depth > 0 else "./"


def canon(path):
    path = path.lstrip("/")
    return f"{SITE_URL}/{path}"


# ───────────────────────── 회차 표기 치환 (자동 갱신으로 새 회차를 빌드할 때) ─────────────────────────
RELABEL_SUBS = []


def install_relabel(meta):
    """data/they-said/meta.json 의 회차·에디션 값이 현재 에디션(2026-11-29 / 2026-12-20)과 다르면
    화면 문구의 회차 날짜·에디션 이름을 그 값으로 바꾼다. 같으면 아무것도 바꾸지 않는다."""
    RELABEL_SUBS.clear()
    en, ko = meta.get("en_week"), meta.get("ko_week")
    tag, ed = meta.get("en_edition_tag"), meta.get("edition")
    if en and en != "2026-11-29":
        RELABEL_SUBS.append(("2026-11-29", en))
    if ko and ko != "2026-12-20":
        RELABEL_SUBS.append(("2026-12-20", ko))
    if tag and tag != "12월 월간 에디션":
        RELABEL_SUBS.append(("12월 월간 에디션", tag))
    if ed and ed != "2026년 12월 에디션":
        RELABEL_SUBS.append(("2026년 12월 에디션", ed))


def relabel(doc):
    for a, b in RELABEL_SUBS:
        doc = doc.replace(a, b)
    return doc


# ───────────────────────── 오늘의 3문제 (결정적 회전) ─────────────────────────

def fnv1a(s: str) -> int:
    h = 2166136261
    for b in s.encode("utf-8"):
        h ^= b
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def mulberry32(seed: int):
    a = seed & 0xFFFFFFFF

    def nxt():
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF
        t = a
        t = ((t ^ (t >> 15)) * (1 | t)) & 0xFFFFFFFF
        t = ((((t + ((t ^ (t >> 7)) * (61 | t)) & 0xFFFFFFFF) & 0xFFFFFFFF) ^ t)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0
    return nxt


def seeded_shuffle(arr, seed):
    out = list(arr)
    rnd = mulberry32(seed)
    for i in range(len(out) - 1, 0, -1):
        j = int(rnd() * (i + 1))
        out[i], out[j] = out[j], out[i]
    return out


def pick_today(index_items, date_str, level="all", theme="all", set_idx=0):
    pool = [q for q in index_items
            if (level == "all" or q["level"] == level) and (theme == "all" or q["theme"] == theme)]
    if not pool:
        pool = list(index_items)
    shuffled = seeded_shuffle(pool, fnv1a(f"{date_str}|{level}|{theme}"))
    total_sets = max(1, len(shuffled) // 3)
    set_idx = set_idx % total_sets
    return [shuffled[(set_idx * 3 + i) % len(shuffled)] for i in range(min(3, len(shuffled)))]


# ───────────────────────── 빈칸 만들기 ─────────────────────────

TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9’'\-]*")


def _norm_tok(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())


def split_blank(sentence: str, answer: str):
    """문장에서 answer(또는 가장 긴 앞부분 토큰열)를 찾아 (앞, 가린부분, 뒤) 반환."""
    toks = [(m.start(), m.end(), m.group(0)) for m in TOKEN_RE.finditer(sentence)]
    ans_toks = [_norm_tok(m.group(0)) for m in TOKEN_RE.finditer(answer)]
    ans_toks = [t for t in ans_toks if t]
    if not toks or not ans_toks:
        return None
    norms = [_norm_tok(t[2]) for t in toks]
    best = (0, -1, -1)  # (matched count, start token idx, end token idx)
    for i in range(len(toks)):
        k = 0
        while i + k < len(toks) and k < len(ans_toks) and norms[i + k] == ans_toks[k]:
            k += 1
        if k > best[0]:
            best = (k, i, i + k - 1)
    if best[0] >= 1:
        k, i0, i1 = best
        start = toks[i0][0]
        end = toks[i1][1]
        return sentence[:start], sentence[start:end], sentence[end:]
    return None


def answer_regex(answer: str):
    """정답 문자열 대소문자 무시 정규식. 토큰 사이 공백만 0~1개 허용(La Croix ↔ LaCroix)."""
    toks = [t for t in answer.split() if t]
    if not toks:
        return None
    return re.compile(r"\s*".join(re.escape(t) for t in toks), re.IGNORECASE)


def answer_spans(sentence: str, answer: str):
    """문장 안에서 정답이 그대로 나타난 모든 구간 (start, end) 목록."""
    rx = answer_regex(answer)
    if not rx:
        return []
    return [(m.start(), m.end()) for m in rx.finditer(sentence)]


def blank_line(sentence: str, spans, primary_idx: int, answer: str):
    """spans 를 빈칸 span 으로 감싼 대본 한 줄 HTML.
    primary_idx 번째는 id="script-blank"(주 빈칸), 나머지는 class="blank blank-extra".
    primary_idx=-1 이면 전부 추가 빈칸(정답 문장이 아닌 다른 문장의 노출)."""
    out = []
    pos = 0
    for k, (st, en) in enumerate(spans):
        out.append(e(sentence[pos:st]))
        cls = "blank" if k == primary_idx else "blank blank-extra"
        idattr = ' id="script-blank"' if k == primary_idx else ""
        out.append(f'<span class="{cls}"{idattr} data-answer="{e(answer)}">{e(sentence[st:en])}</span>')
        pos = en
    out.append(e(sentence[pos:]))
    return "".join(out)


def find_answer_line(sentences, answer: str):
    """대표 발췌에서 정답 문장 = 정답 문자열이 그대로 나온 첫 문장.
    문자열 전체 일치가 없으면(보기 표기와 원문 표기가 다른 13문제) 토큰 부분 일치(split_blank)로 찾는다."""
    for i, s in enumerate(sentences):
        if answer_spans(s, answer):
            return i
    for i, s in enumerate(sentences):
        if split_blank(s, answer):
            return i
    return 0


# ───────────────────────── 공통 레이아웃 ─────────────────────────

NAV = [
    ("home", "index.html", "오늘의 3문제"),
    ("library", "library/index.html", "전체 60문제"),
    ("predict", "predict/index.html", "1위 예측 게임"),
    ("edition", "w/2026-12/index.html", "12월 에디션"),
    ("about", "about/index.html", "안내"),
]


def page_head(*, title, desc, path, depth, og_img, og_type="website", extra_jsonld=None, extra_style=""):
    r = rel(depth)
    canonical = canon(path)
    og_url = f"{SITE_URL}{og_img}" if og_img.startswith("/") else canon(og_img)
    jsonld = ""
    if extra_jsonld:
        jsonld = ('<script type="application/ld+json">' +
                  json.dumps(extra_jsonld, ensure_ascii=False).replace("</", "<\\/") + "</script>\n")
    return (
        "<!doctype html>\n"
        '<html lang="ko" data-base="' + r + '">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{e(title)}</title>\n"
        f'<meta name="description" content="{e(desc)}">\n'
        f'<link rel="canonical" href="{e(canonical)}">\n'
        f'<meta property="og:type" content="{og_type}">\n'
        '<meta property="og:site_name" content="They said">\n'
        f'<meta property="og:title" content="{e(title)}">\n'
        f'<meta property="og:description" content="{e(desc)}">\n'
        f'<meta property="og:url" content="{e(canonical)}">\n'
        f'<meta property="og:image" content="{e(og_url)}">\n'
        '<meta property="og:image:width" content="1200">\n'
        '<meta property="og:image:height" content="630">\n'
        '<meta property="og:locale" content="ko_KR">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        '<meta name="theme-color" content="#F4EFE3">\n'
        '<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 64 64%27%3E%3Crect width=%2764%27 height=%2764%27 fill=%27%23F4EFE3%27/%3E%3Crect x=%278%27 y=%2710%27 width=%2748%27 height=%274%27 fill=%27%2317150F%27/%3E%3Crect x=%278%27 y=%2750%27 width=%2748%27 height=%274%27 fill=%27%2317150F%27/%3E%3Ctext x=%2732%27 y=%2742%27 font-family=%27Georgia,serif%27 font-size=%2728%27 font-weight=%27700%27 text-anchor=%27middle%27 fill=%27%2317150F%27%3ETS%3C/text%3E%3C/svg%3E">\n'
        f'<link rel="stylesheet" href="{r}assets/style.css">\n'
        f"<style>{CRITICAL_CSS}{extra_style}</style>\n"
        f"{jsonld}</head>\n"
    )


def masthead(depth, section, meta):
    r = rel(depth)
    items = []
    for key, href, label in NAV:
        cur = ' aria-current="page"' if key == section else ""
        items.append(f'<li><a href="{r}{href}"{cur}>{e(label)}</a></li>')
    return (
        '<a class="skip" href="#main">본문으로</a>\n'
        '<header class="masthead wrap">\n'
        '  <div class="masthead-top"><span>미국판 GenRank.com · AI 답변 원문</span>'
        f'<span>{e(meta["edition"])} · {e(meta["en_week"])} 회차</span></div>\n'
        f'  <a class="masthead-name" href="{r}index.html">THEY SAID</a>\n'
        '  <p class="masthead-sub">미국 AI가 진짜 쓴 영어 문장으로, 하루 3분 영어 듣기</p>\n'
        f'  <nav aria-label="주요 메뉴"><ul class="nav-list">{"".join(items)}</ul></nav>\n'
        '  <p class="edition-strip"><strong>출처: <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com</a></strong> · 미국판 2026년 12월 에디션'
        f'(2026-11-29 회차 · 월간) · 한국판 2026-12-20 주간</p>\n'
        '</header>\n'
    )


def footer(depth, meta):
    r = rel(depth)
    return (
        '<footer class="site-footer wrap">\n'
        '  <ul class="footer-nav">'
        f'<li><a href="{r}index.html">오늘의 3문제</a></li>'
        f'<li><a href="{r}library/index.html">전체 60문제</a></li>'
        f'<li><a href="{r}predict/index.html">1위 예측 게임</a></li>'
        f'<li><a href="{r}w/2026-12/index.html">12월 에디션</a></li>'
        f'<li><a href="{r}about/index.html">자료와 방법</a></li>'
        f'<li><a href="{r}offline/index.html">자료를 받지 못했을 때</a></li>'
        '</ul>\n'
        '  <p><strong>출처: <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com</a></strong> — 미국판 2026년 12월 에디션(2026-11-29 회차 · 월간)과 '
        '한국판 2026-12-20 주간 순위를 사용했습니다. 답변은 AI가 생성한 원문이며 GenRank.com의 의견이나 '
        '품질·판매 순위가 아닙니다. '
        '<a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">미국판 사이트</a> · '
        '<a href="https://www.genrank.com/ko-kr" target="_blank" rel="noopener">한국판 사이트</a></p>\n'
        '  <p>They said는 GenRank.com과 별개의 학습 도구이며 GenRank.com의 보증이나 제휴를 받지 않습니다. '
        '제작 보조에 AI 도구를 사용했습니다. · 개인정보 수집·로그인·광고 없음</p>\n'
        '</footer>\n'
    )


def sys_banners(depth):
    """v4: 정적 HTML 에 오류·오프라인·지연 안내 문구를 미리 넣지 않는다.
    실제로 fetch 실패·오프라인·스크립트 오류가 났을 때만 app.js 가 배너를 동적으로 만든다."""
    return '<div id="sys-banners"></div>\n\n'


# v4: 4초 지연 감시도 app.js 안에서 한다(정적 HTML·별도 인라인 스크립트에 안내 문구 없음).
SLOW_WATCHDOG = ""


def page_shell(*, title, desc, path, depth, section, meta, body, og_img,
               og_type="website", extra_jsonld=None, page_id="", body_data="", extra_scripts="", extra_style=""):
    return relabel(
        page_head(title=title, desc=desc, path=path, depth=depth, og_img=og_img,
                  og_type=og_type, extra_jsonld=extra_jsonld, extra_style=extra_style)
        + f'<body data-page="{page_id}"{body_data}>\n'
        + sys_banners(depth)
        + masthead(depth, section, meta)
        + body
        + footer(depth, meta)
        + extra_scripts
        + f'<script src="{rel(depth)}assets/app.js" defer></script>\n'
        + "</body>\n</html>\n"
    )


def inline_json(obj, script_id):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    raw = raw.replace("</", "<\\/")
    return f'<script type="application/json" id="{script_id}">{raw}</script>\n'


# ───────────────────────── 페이지들 ─────────────────────────

def rank_rows(rankings, week_label, lang):
    out = []
    for x in rankings:
        out.append(
            f'<li class="rank-item" data-genrank-source="{e(x["url"])}">'
            f'<span class="rank-num">{x["rank"]}</span>'
            '<div class="rank-body">'
            f'<div class="rank-name"><a href="{e(x["url"])}" target="_blank" rel="noopener">{e(x["name"])}</a></div>'
            '<div class="rank-meta">'
            f'<span class="rank-score">점수 {x["score"]:.1f}</span>'
            f'<span class="rank-src">출처: {gr_cite(x["url"], week_label)}</span>'
            '</div></div></li>'
        )
    return "".join(out)


def glossary_rows(glossary):
    if not glossary:
        return '<p class="small">이 발췌에서 따로 짚을 표현을 찾지 못했습니다.</p>'
    rows = "".join(f'<div class="term-row"><dt>{e(g["term"])}</dt><dd>{e(g["meaning"])}</dd></div>' for g in glossary)
    return f"<dl>{rows}</dl>"


def _ext_link(href, label, internal=False, cls="fact-link"):
    attrs = '' if internal else ' target="_blank" rel="noopener"'
    return f'<a class="{cls}" href="{e(href)}"{attrs}>{e(label)}</a>'


def _week_for_url(url):
    return "2026-12-20 주간" if "/ko-kr/" in str(url) else "2026-11-29 회차"


def render_fact_card(fact):
    """홈 '데이터에서 새로 찾은 사실' 카드 1장 — 모든 숫자는 dataset.json 계산값.
    v4: 카드 통계·각 데이터 줄 바로 옆에 <cite> 로 실제 GenRank.com 원문 주소와 측정 주를 붙인다."""
    rows_html = ""
    if fact.get("rows"):
        items = []
        for row in fact["rows"]:
            links = "".join(_ext_link(l["href"], l["label"], l.get("internal", False)) for l in row.get("links", []))
            src = ""
            if row.get("src_url"):
                src = gr_cite(row["src_url"], _week_for_url(row["src_url"]))
            if row.get("src_url_ko"):
                src += (" · " if src else "") + gr_cite(row["src_url_ko"], _week_for_url(row["src_url_ko"]))
            items.append(
                f'<li class="fact-row" data-genrank-source="{e(row.get("src_url") or row.get("src_url_ko") or "")}">'
                f'<span class="fact-row-main">{e(row["main"])}</span>'
                f'<span class="fact-row-sub">{e(row["sub"])}</span>'
                + (f'<span class="fact-row-src">출처: {src}</span>' if src else '')
                + (f'<span class="fact-row-links">{links}</span>' if links else '')
                + '</li>'
            )
        rows_html = (
            f'<p class="fact-rows-label">{e(fact["rows_label"])}</p>'
            f'<ul class="fact-rows">{"".join(items)}</ul>'
        )
    local = "".join(_ext_link(l["href"], l["label"], True) for l in fact.get("local_links", []))
    glinks = fact.get("genrank_links", [])
    gr = "".join(_ext_link(l["href"], "GenRank.com 원문 → " + l["label"].replace("GenRank.com ", ""))
                 for l in glinks)
    # 큰 통계 숫자 바로 밑에 원문 출처 cite 를 둔다(카드 하단 링크와 별개로 데이터 옆 인정).
    top_cites = " · ".join(gr_cite(l["href"], _week_for_url(l["href"])) for l in glinks[:2])
    first_url = glinks[0]["href"] if glinks else ""
    return (
        f'<article class="fact-card" id="fact-{e(fact["id"])}" data-genrank-source="{e(first_url)}">\n'
        f'  <p class="fact-kicker">{e(fact["kicker"])}</p>\n'
        f'  <p class="fact-stat">{e(fact["stat"])}</p>\n'
        + (f'  <p class="fact-cite">근거 데이터: {top_cites}</p>\n' if top_cites else '')
        + f'  <h3>{e(fact["title"])}</h3>\n'
        f'  <p class="fact-body">{e(fact["body"])}</p>\n'
        f'  <p class="fact-evidence">{e(fact["evidence"])}</p>\n'
        f'  {rows_html}\n'
        f'  <div class="fact-links">{local}{gr}</div>\n'
        '</article>'
    )


def render_contrast_card(c):
    move = ""
    if c.get("ko_in_en") and c["ko_in_en"] > 1:
        move = f'한국판 1위 {e(c["ko_name"])}은 미국판에서 {c["ko_in_en"]}위'
    elif c.get("ko_in_en") == 1:
        move = '미국판·한국판 1위가 같습니다'
    else:
        move = '미국판 5위 안에는 없는 이름'
    q_link = (f'<a class="fact-link" href="q/{e(c["q_slug"])}/index.html">문제 풀기: {e(c["q_text"])} →</a>'
              if c.get("q_slug") else '')
    return (
        f'<article class="vs-card" data-genrank-source="{e(c["url_en"])}">\n'
        f'  <p class="vs-cat">{e(c["cat_name_ko"])} · <span lang="en">{e(c["cat_name_en"])}</span></p>\n'
        f'  <div class="vs-row vs-us" data-genrank-source="{e(c["url_en"])}"><span class="vs-flag">미국판 1위</span>'
        f'<span class="vs-name" lang="en">{e(c["en_name"])}</span><span class="vs-score">점수 {c["en_score"]:.1f}</span>'
        f'<span class="vs-src">출처: {gr_cite(c["url_en"], "2026-11-29 회차")}</span></div>\n'
        f'  <div class="vs-row vs-ko" data-genrank-source="{e(c["url_ko"])}"><span class="vs-flag">한국판 1위</span>'
        f'<span class="vs-name">{e(c["ko_name"])}</span><span class="vs-score">점수 {c["ko_score"]:.1f}</span>'
        f'<span class="vs-src">출처: {gr_cite(c["url_ko"], "2026-12-20 주간")}</span></div>\n'
        f'  <p class="vs-move">{move}</p>\n'
        '  <div class="fact-links">'
        f'{q_link}'
        f'<a class="fact-link" href="c/{e(c["cat_key"])}/index.html">카테고리 비교 →</a>'
        f'<a class="fact-link" href="{e(c["url_en"])}" target="_blank" rel="noopener">GenRank.com 미국판 →</a>'
        f'<a class="fact-link" href="{e(c["url_ko"])}" target="_blank" rel="noopener">GenRank.com 한국판 →</a>'
        '</div>\n'
        '</article>'
    )


def render_weekly_band(weekly):
    """v4: 저장된 2026-12-27 주간 응답에서 계산한 '이번 주 실제 변화' 카드.
    데이터가 실제로 있을 때만(weekly JSON) 표시한다."""
    if not weekly:
        return ""
    cat = weekly["category"]
    week = weekly["week_start"]
    prev_week = weekly["previous_week"]
    rows = weekly.get("ranking_rows") or []
    movers = (weekly.get("movers") or [])[:3]
    qc = weekly.get("question_check") or {}
    wk_label = f"{week} 주간"
    prev_label = f"{prev_week} 주간"
    rows_html = []
    for r in rows[:3]:
        if r.get("previous_score") is not None:
            score_txt = f'{r["previous_score"]:.1f} → {r["score"]:.1f} ({r["score_delta"]:+.1f})'
        else:
            score_txt = f'{r["score"]:.1f} · {r["rank_change"]}'
        rows_html.append(
            f'<li class="wk-row" data-genrank-source="{e(r["url"])}">'
            f'<span class="wk-rank">{r["rank"]}</span>'
            f'<span class="wk-name">{e(r["name"])}</span>'
            f'<span class="wk-score">{e(score_txt)}</span>'
            f'<span class="wk-src">{gr_cite(r["url"], wk_label)}</span></li>'
        )
    movers_html = "".join(
        f'<li data-genrank-source="{e(m["url"])}"><strong>{e(m["name"])}</strong> {e(m["rank_change"])} '
        f'<span class="wk-src">{gr_cite(m["url"], wk_label)}</span></li>'
        for m in movers
    )
    qc_html = ""
    if qc and qc.get("responses_total"):
        models = ", ".join(qc.get("sodium_mg_models") or [])
        others = ", ".join(qc.get("other_models_sodium_mg_zero") or [])
        qc_html = (
            f'<p class="wk-finding"><strong>같은 주 라면 질문 {qc.get("questions")}개 × AI 6곳 = {qc.get("responses_total")}답변</strong> 가운데 '
            f'<strong>나트륨 mg 숫자를 적은 답은 {qc.get("sodium_mg_responses")}개</strong>였고 모두 {e(models)} 몫입니다. '
            f'나머지 {e(others)} {qc.get("other_models_response_count")}답변에는 나트륨 mg 숫자가 없었습니다 '
            f'("나트륨"이라는 단어만 쓴 답은 {qc.get("sodium_word_responses")}개).</p>'
        )
    sources = [
        gr_cite(cat["url"], wk_label),
        gr_cite("https://www.genrank.com/ko-kr/q/instant-noodles-ready-meals-ko", wk_label),
        gr_cite("https://www.genrank.com/ko-kr/q/food-instant-best-diet-meal", wk_label),
    ]
    return f'''<section class="weekly-band" id="weekly-update" aria-labelledby="weekly-h" data-genrank-source="{e(cat["url"])}">
  <p class="kicker">이번 주 새 데이터 · {e(prev_week)} → {e(week)} · 한국판 주간</p>
  <h2 id="weekly-h">라면·간편식 3위가 바뀌었습니다 — 노브랜드 → 햇반</h2>
  <p class="small">GenRank 한국판 <strong>{e(week)} 주간</strong>(방법론 v{e(weekly.get("methodology_version") or "-")})이 완료되어, 이미 받아 둔 API 응답으로 확인한 실제 변화입니다. 라면·간편식 1개 주제 순위와 라면 질문 {qc.get("questions", 3)}개 응답만 먼저 반영했고, 30개 주제 전체 갱신은 다음 자동 갱신(월요일 12:00 KST)에서 이어집니다.</p>
  <ol class="wk-list">{"".join(rows_html)}</ol>
  <p class="wk-sub">순위가 크게 움직인 곳 ({e(prev_label)} → {e(wk_label)})</p>
  <ul class="wk-movers">{movers_html}</ul>
  {qc_html}
  <p class="tiny">출처: {" · ".join(sources)} · 카테고리 API: <code>{e(cat["api"])}</code></p>
</section>'''


def build_example_preview(meta, questions, today_slugs):
    """v4: 자바스크립트가 없어도 첫 HTML에서 실제 문제의 발췌·보기·정답·풀이 결과를 보여 주는 미리보기.
    오늘의 3문제와 겹치지 않는 문제를 고른다(스포일러 0)."""
    pool = [q for q in questions if q["slug"] not in set(today_slugs)]
    if not pool:
        return ""
    def _has_verbatim(x):
        rx0 = answer_regex(x["quiz"]["answer"])
        return bool(rx0 and any(rx0.search(s) for s in x["clips"][x["featured"]]["sentences"]))
    # 정답이 대표 발췌에 글자 그대로 나와야 형광 강조가 온전히 보인다 → 그런 A2 문제를 우선 고른다.
    q = (next((x for x in pool if x.get("level") == "A2" and _has_verbatim(x)), None)
         or next((x for x in pool if _has_verbatim(x)), None)
         or next((x for x in pool if x.get("level") == "A2"), pool[0]))
    f = q["clips"][q["featured"]]
    ans = q["quiz"]["answer"]
    rx = answer_regex(ans)
    quote_html = []
    for s in f["sentences"]:
        out, pos = [], 0
        if rx:
            for m in rx.finditer(s):
                out.append(e(s[pos:m.start()]))
                out.append(f'<mark class="demo-fill">{e(m.group(0))}</mark>')
                pos = m.end()
        out.append(e(s[pos:]))
        quote_html.append(f'<p lang="en">{"".join(out)}</p>')
    opts_html = []
    for letter, opt in zip("ABC", q["quiz"]["options"]):
        cls = "option-btn is-correct" if letter == q["quiz"]["correct_letter"] else "option-btn"
        opts_html.append(
            f'<li class="{cls}"><span class="letter" aria-hidden="true">{letter}</span><span>{e(opt)}</span></li>'
        )
    return f'''<section class="preview-card rule-top" id="example-preview" aria-labelledby="preview-h" data-genrank-source="{e(q["url_en"])}">
  <div class="sec-head"><h2 id="preview-h">예시 풀이 미리보기</h2><span class="num">JS 없이도 보임 · 실제 문제 {q["id"]:02d}</span></div>
  <p class="small">실제 문제 화면에서 이렇게 풉니다. 오늘의 3문제와 겹치지 않는 문제로 먼저 보여 드립니다.</p>
  <p class="kicker">QUESTION {q["id"]:02d} / 60 · {e(q["category_name_ko"])} · {e(q["level"])} · 약 {fmt_sec(f["seconds"])} · 2026-11-29 회차</p>
  <h3 lang="en">{e(q["text"])}</h3>
  <blockquote class="preview-quote">{"".join(quote_html)}</blockquote>
  <ul class="preview-options" aria-label="보기 (정답 표시 예시)">{"".join(opts_html)}</ul>
  <p class="preview-result"><span class="result-stamp">정답</span> {q["quiz"]["correct_letter"]}. {e(ans)} — 이 발췌에서 AI가 가장 먼저 언급한 이름입니다.</p>
  <p class="small">문제 페이지에서는 [듣기]로 대본을 가린 뒤 빈칸을 고르고, 정답 뒤에 <strong>다음 1문제</strong>·<strong>오답 복습</strong>·<strong>AI 6곳 답변 나란히 비교</strong>가 이어집니다.</p>
  <p class="tiny">출처: {gr_cite(q["url_en"], "2026-11-29 회차")} · <a href="q/{e(q["slug"])}/index.html">이 문제 풀어보기 →</a></p>
</section>'''


def build_home(meta, categories, questions, qmeta, today_index_items, today_slugs, discoveries=None, weekly=None):
    depth = 0
    r = rel(depth)
    themes = meta["themes"]
    theme_chips = ['<button class="chip" type="button" data-theme="all" aria-pressed="true">전체</button>']
    for t in themes:
        theme_chips.append(f'<button class="chip" type="button" data-theme="{e(t["id"])}" aria-pressed="false">{e(t["name_ko"])}</button>')

    # 빌드 날짜(2026-12-26) 기준 오늘의 3문제 정적 렌더 (JS가 실제 오늘 날짜로 다시 그림)
    by_slug = {q["slug"]: q for q in questions}
    today_items_html = []
    for i, slug in enumerate(today_slugs):
        q = by_slug[slug]
        f = q["clips"][q["featured"]]
        today_items_html.append(
            f'<li class="today-item" data-slug="{e(slug)}" data-genrank-source="{e(q["url_en"])}">'
            f'<div class="q-no">문제 {i + 1} / {len(today_slugs)}</div>'
            f'<div class="q-text">{e(q["text"])}</div>'
            f'<div class="q-meta">{e(q["category_name_ko"])} · {e(theme_name(meta, q["theme"]))} · '
            f'<span class="tag level">{e(q["level"])}</span> · 약 {fmt_sec(f["seconds"])} · 미국판 {e(q["week_en"])} 회차 · '
            f'{gr_cite(q["url_en"], "2026-11-29 회차")}</div>'
            '<div class="today-actions">'
            f'<button class="btn js-play" type="button" data-slug="{e(slug)}" aria-pressed="false">{ICON_PLAY}<span class="js-play-label">듣기</span></button>'
            f'<a class="btn" href="{r}q/{e(slug)}/index.html">문제 풀기 →</a>'
            '</div></li>'
        )

    cat_blocks = []
    for c in categories:
        if c["theme"] not in [t["id"] for t in themes]:
            continue
        qlinks = []
        for slug in c["questions"]:
            q = by_slug[slug]
            f = q["clips"][q["featured"]]
            qlinks.append(
                f'<li data-genrank-source="{e(q["url_en"])}"><a href="{r}q/{e(slug)}/index.html"><span class="q-en">{e(q["text"])}</span>'
                f'<span class="q-side"><span class="tag level">{e(q["level"])}</span> {fmt_sec(f["seconds"])} →</span></a>'
                f'<span class="q-src">출처: {gr_cite(q["url_en"], "2026-11-29 회차")}</span></li>'
            )
        cat_blocks.append(
            f'<div class="cat-block" data-genrank-source="{e(c["url_en"])}"><h3><a href="{r}c/{e(c["key"])}/index.html">{e(c["name_en"])}</a>'
            f'<span class="cat-ko">{e(c["name_ko"])}</span></h3>'
            f'<ul class="q-link-list">{"".join(qlinks)}</ul>'
            f'<p class="cat-src">출처: {gr_cite(c["url_en"], "2026-11-29 회차")} · {gr_cite(c["url_ko"], "2026-12-20 주간")}</p></div>'
        )

    facts = (discoveries or {}).get("facts") or []
    contrast = (discoveries or {}).get("contrast") or []
    facts_html = "\n".join(render_fact_card(x) for x in facts)
    contrast_html = "\n".join(render_contrast_card(x) for x in contrast)

    example_html = build_example_preview(meta, questions, today_slugs)
    weekly_html = render_weekly_band(weekly)
    body = f'''<main id="main" class="wrap">
<section class="hero">
  <p class="kicker">아침 지하철 8시 · 3분 영어 듣기</p>
  <h1>미국 AI가 'best'라고 말할 때, 어떤 영어를 쓸까?</h1>
  <p class="one-line">아침 지하철 8시, 미국 AI가 진짜 쓴 영어 문장으로 3분 듣기.</p>
  <p class="hero-meta"><span>미국판 GenRank.com</span><span><strong>2026년 12월 에디션</strong> (2026-11-29 회차)</span><span>매일 다른 문제 3개</span></p>
  <p class="lede">미국 AI 6곳이 “What are the best…” 질문에 답한 영어 원문에서 2~4문장을 그대로 발췌했습니다. 듣고, 빈칸에 들어갈 이름을 고르고, 같은 카테고리의 한국판 1위와 비교하세요.</p>
  <div class="cta-row">
    <a class="btn btn-primary" href="#today-h" id="cta-start">지금 바로 시작: 오늘의 3문제 →</a>
    <a class="btn" href="#review-h" id="cta-review">복습함 보기 <span class="count-badge" id="cta-review-count">0</span></a>
  </div>
  <div class="prefs">
    <div class="pref-group" id="pref-level" role="group" aria-label="난이도 선택">
      <span class="pref-label">난이도</span>
      <button class="chip" type="button" data-level="all" aria-pressed="true">전체</button>
      <button class="chip" type="button" data-level="A2" aria-pressed="false">A2</button>
      <button class="chip" type="button" data-level="B1" aria-pressed="false">B1</button>
    </div>
    <div class="pref-group" id="pref-theme" role="group" aria-label="주제 선택">
      <span class="pref-label">주제</span>
      {"".join(theme_chips)}
    </div>
  </div>
</section>

{example_html}

{weekly_html}

<section class="predict-band" aria-labelledby="predict-h" id="predict">
  <p class="kicker">30초 예측 게임 · 새 형식</p>
  <h2 id="predict-h">누가 1위라 말했을까?</h2>
  <p>미국 AI 6곳과 한국 AI가 같은 주제에서 1위로 꼽은 이름을 맞혀 보세요. 3개 주제 × 2단(미국판 1위 → 한국판 1위) = 6번 예측, 30초.</p>
  <a class="btn btn-primary" href="predict/index.html" id="cta-predict">1위 예측 게임 시작 →</a>
</section>

<section aria-labelledby="vs-h" class="rule-top" id="vs">
  <div class="sec-head"><h2 id="vs-h">미국 AI vs 한국 AI — 같은 질문, 다른 1위</h2><span class="num">2026-11-29 vs 2026-12-20</span></div>
  <p class="small">같은 카테고리라도 미국판 GenRank.com 1위와 한국판 1위는 다를 때가 많습니다. 미국판과 한국판은 서로 다른 지수이며, 아래 점수는 각 에디션의 카테고리 점수입니다.</p>
  <div class="vs-grid">{contrast_html}</div>
  <p class="tiny">출처: <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com 미국판</a> 2026-11-29 회차(12월 월간 에디션) · <a href="https://www.genrank.com/ko-kr" target="_blank" rel="noopener">한국판</a> 2026-12-20 주간</p>
</section>

<section aria-labelledby="facts-h" class="rule-top" id="facts">
  <div class="sec-head"><h2 id="facts-h">데이터에서 새로 찾은 사실</h2><span class="num">284편 · 60문제 실측</span></div>
  <p class="lede">GenRank.com 2026년 12월 에디션 응답에서 They said가 직접 뽑은 284편 발췌와 30개 주제 순위를 코드로 세어 찾은 <strong>미국 AI vs 한국 AI 대조·예측형 사실 5가지</strong>입니다 — 1위 교체, 순위 역전, 모델별 답변 길이, 유일한 공통 1위, 인용 출처 편중. 추정 없이 dataset.json에서 계산했고, 각 사실마다 해당 문제와 GenRank.com 원문 링크를 붙였습니다.</p>
  {facts_html}
  <p class="tiny">모든 숫자는 화면에 쓰는 것과 같은 dataset.json(미국판 2026-11-29 회차 · 한국판 2026-12-20 주간 캐시)에서 scripts/discoveries.py가 계산합니다. 출처: GenRank.com</p>
</section>

<section aria-labelledby="today-h">
  <div class="sec-head"><h2 id="today-h">오늘의 3문제</h2><span class="num" id="today-date">2026년 12월 26일 토요일</span></div>
  <div class="player">
    <div class="player-top">
      <button class="btn btn-primary btn-block" id="today-play-all" type="button" aria-pressed="false">{ICON_PLAY}<span id="today-play-all-label">오늘의 3문제 듣기</span></button>
    </div>
    <p class="player-status" id="home-status" role="status" aria-live="polite">버튼을 누르면 1번 문제부터 차례로 읽어 줍니다. (브라우저 영어 음성, en-US)</p>
  </div>
  <p class="small" id="today-progress" style="margin-top:10px">오늘 3문제 중 0문제 완료</p>
  <ol class="today-list" id="today-list">{"".join(today_items_html)}</ol>
  <noscript><p class="small">자바스크립트가 꺼져 있어 빌드 날짜({BUILD_DATE}) 기준 3문제를 보여 드립니다. 날짜별 회전과 채점은 자바스크립트로 동작하며, 문제 페이지는 자바스크립트 없이도 대본과 정답을 읽을 수 있습니다.</p></noscript>
  <div class="btn-row" style="margin-top:12px">
    <button class="btn btn-quiet" id="today-copy" type="button">오늘의 3문제 복사</button>
  </div>
  <div class="callout green" id="today-complete" hidden>
    <p><strong>오늘의 3문제를 다 풀었습니다.</strong> 다음 3문제를 열거나, 오늘 푼 문제를 복사해 두세요.</p>
    <div class="btn-row"><button class="btn" id="today-next-set" type="button">다음 3문제 열기 →</button></div>
  </div>
  <p class="tiny" style="margin-top:8px">같은 60문제를 날짜마다 다른 순서로, 하루 3문제씩 냅니다. 이번 에디션은 2026년 12월 에디션(2026-11-29 회차)으로 고정되어 있습니다. 연속 일수 같은 스트릭은 두지 않았습니다.</p>
</section>

<section aria-labelledby="review-h" class="rule-top" id="review">
  <div class="sec-head"><h2 id="review-h">복습함</h2><span class="num">이 기기에만 저장</span></div>
  <p class="small">틀린 문제의 정답 문장과 문제 페이지에서 <strong>복습함에 담기</strong>로 저장한 문제가 이 기기에 쌓입니다(로그인 없음). 목록은 클립보드로 복사해 메모 앱에 붙여 넣을 수 있습니다.</p>
  <ul class="clip-list" id="review-list"><li class="clip-row"><p class="clip-empty">틀린 문장과 저장한 문제가 아직 없습니다. 문제를 풀고 틀리거나 '복습함에 담기'를 누르면 여기에 담깁니다.</p></li></ul>
  <div class="btn-row"><button class="btn btn-quiet" id="review-copy" type="button" disabled>복습함 목록 복사</button><a class="btn btn-quiet" href="library/index.html?saved=1">전체 문제에서 복습함만 보기 →</a></div>
</section>

<section aria-labelledby="cats-h" class="rule-top">
  <div class="sec-head"><h2 id="cats-h">이번 에디션 주제 30개</h2><span class="num">2026-11-29 회차</span></div>
  <div class="cat-grid">{"".join(cat_blocks)}</div>
  <p class="tiny">주제 제목을 누르면 카테고리 페이지로 갑니다. 측정 주: 미국판 2026-11-29 회차(12월 월간 에디션) · 한국판 2026-12-20 주간. 출처: GenRank.com</p>
</section>
</main>
'''
    index_payload = [
        {
            "id": q["id"], "slug": q["slug"], "text": q["text"], "cat_en": q["category_name_en"],
            "cat_ko": q["category_name_ko"], "theme": q["theme"], "theme_ko": theme_name(meta, q["theme"]),
            "level": q["level"], "seconds": q["clips"][q["featured"]]["seconds"], "week": q["week_en"],
            "url": f"q/{q['slug']}/index.html", "url_en": q["url_en"],
        } for q in questions
    ]
    clips_payload = {}
    for q in questions:
        f = q["clips"][q["featured"]]
        clips_payload[q["slug"]] = {
            "s": f["sentences"], "b": q["_answer_line"], "ans": q["quiz"]["answer"],
            "opts": q["quiz"]["options"], "letter": q["quiz"]["correct_letter"], "secs": f["seconds"],
        }
    extra = inline_json(index_payload, "ts-index") + inline_json(clips_payload, "ts-clips")

    title = "They said — 미국 AI 답변 원문으로 3분 영어 듣기 | GenRank.com 2026년 12월 에디션"
    desc = ("아침 지하철 8시, 미국 AI가 진짜 쓴 영어 문장으로 3분 듣기. 미국판 GenRank.com "
            "2026년 12월 에디션(2026-11-29 회차) AI 답변 원문 발췌 60문제. 매일 다른 문제 3개, "
            "빈칸 채우기와 한국판 1위 비교 코다, 284편 데이터에서 새로 찾은 사실 5개, 정답 뒤 바로 해 보기. 출처: GenRank.com")
    jsonld = {
        "@context": "https://schema.org", "@type": "WebSite", "name": "They said",
        "url": SITE_URL + "/", "inLanguage": "ko",
        "description": desc,
    }
    doc = page_shell(
        title=title, desc=desc, path="index.html", depth=depth, section="home", meta=meta, body=body,
        og_img="/assets/og/home.png", og_type="website", extra_jsonld=jsonld,
        page_id="home", extra_scripts=extra,
    )
    (DIST / "index.html").write_text(doc, encoding="utf-8")


def theme_name(meta, tid):
    for t in meta["themes"]:
        if t["id"] == tid:
            return t["name_ko"]
    return tid


def fmt_sec(sec):
    sec = int(round(sec or 0))
    return f"{sec // 60}:{sec % 60:02d}"


def build_question(meta, cat, q, idx, total, prev_q, next_q, sibling_q=None, first_q=None):
    depth = 2  # q/<slug>/index.html
    r = rel(depth)
    f = q["clips"][q["featured"]]
    ans_line = q["_answer_line"]
    answer = q["quiz"]["answer"]

    # 대본 줄 (대표 발췌) — 정답 문장에는 주 빈칸, 정답이 또 나오는 다른 문장·같은 문장의 추가 등장은 전부 빈칸(.blank-extra)
    lines_html = []
    has_blank = False
    total_blanks = 0
    for i, s in enumerate(f["sentences"]):
        spans = answer_spans(s, answer)
        if i == ans_line and spans:
            lines_html.append(f'<li class="script-line is-answer" lang="en">{blank_line(s, spans, 0, answer)}</li>')
            has_blank = True
            total_blanks += len(spans)
        elif spans:
            lines_html.append(f'<li class="script-line" lang="en">{blank_line(s, spans, -1, answer)}</li>')
            total_blanks += len(spans)
        elif i == ans_line:
            parts = split_blank(s, answer)
            if parts:
                before, middle, after = parts
                line_html = f'{e(before)}<span class="blank" id="script-blank" data-answer="{e(answer)}">{e(middle)}</span>{e(after)}'
                has_blank = True
                total_blanks += 1
            else:
                line_html = e(s)
            lines_html.append(f'<li class="script-line is-answer" lang="en">{line_html}</li>')
        else:
            lines_html.append(f'<li class="script-line" lang="en">{e(s)}</li>')
    if not has_blank:
        # 빈칸을 못 만든 예외: 정답 문장 아래 별도 표시
        lines_html[ans_line if ans_line < len(lines_html) else 0] += (
            f'<span class="blank" id="script-blank" data-answer="{e(answer)}" hidden>{e(answer)}</span>')
        total_blanks += 1

    options_html = "".join(
        f'<button class="option-btn" type="button" data-letter="{letter}">'
        f'<span class="letter" aria-hidden="true">{letter}</span><span>{e(opt)}</span></button>'
        for letter, opt in zip("ABC", q["quiz"]["options"])
    )

    detail = q["coda"]
    en_rows = rank_rows(detail["rankings_en"], "2026-11-29 회차 (12월 월간 에디션)", "en")
    ko_rows = rank_rows(detail["rankings_ko"], "2026-12-20 주간", "ko")

    clip_rows = []
    compare_rows = []
    for ci, c in enumerate(q["clips"]):
        w = c.get("weight")
        wtxt = f" · 가중치 {round(w * 100)}%" if isinstance(w, (int, float)) else ""
        paras = "".join(f'<p lang="en">{e(s)}</p>' for s in c["sentences"])
        first_name = ((c.get("answer_entity") or {}).get("name") or "—")
        compare_rows.append(
            f'<tr data-genrank-source="{e(c["source_url"])}"><th scope="row">{e(c["model_name"])}</th>'
            f'<td data-label="먼저 꼽은 이름">{e(first_name)}</td><td data-label="분량">{c["words"]}단어 · {fmt_sec(c["seconds"])}</td>'
            f'<td data-label="원문">{gr_cite(c["source_url"], "2026-11-29 회차")}</td></tr>'
        )
        clip_rows.append(
            f'<li class="clip-row" id="clip-{ci}" data-genrank-source="{e(c["source_url"])}">'
            f'<div class="clip-head"><span class="clip-model">{e(c["model_name"])}</span>'
            f'<span class="clip-provider">{e(c["provider"])}{wtxt}</span></div>'
            f'<blockquote class="clip-quote">{paras}</blockquote>'
            f'<div class="clip-actions"><button class="btn btn-quiet clip-play" type="button" data-clip="{ci}" aria-pressed="false">{ICON_PLAY}이 발췌 듣기</button></div>'
            '<div class="clip-source">'
            f'<span>출처: {gr_cite(c["source_url"])}</span>'
            f'<span>측정 주: 2026-11-29 회차 (12월 월간 에디션)</span>'
            f'<span>약 {fmt_sec(c["seconds"])}</span>'
            '</div></li>'
        )
    clip_compare = (
        '<div class="clip-compare">'
        '<p class="fact-rows-label">AI 6곳 답변 나란히 비교 (첫 이름 · 분량 · GenRank.com 원문)</p>'
        '<table class="data-table"><thead><tr><th>AI 모델</th><th>답변에서 먼저 꼽은 이름</th><th>분량</th><th>원문</th></tr></thead>'
        f'<tbody>{"".join(compare_rows)}</tbody></table></div>'
    )

    prev_html = ""
    next_html = ""
    if prev_q:
        prev_html = (f'<a class="btn" href="{r}q/{e(prev_q["slug"])}/index.html">'
                     '<span><span class="pn-label">← 이전 문제</span>'
                     f'<span class="pn-title">{e(prev_q["text"])}</span></span></a>')
    if next_q:
        next_html = (f'<a class="btn" href="{r}q/{e(next_q["slug"])}/index.html">'
                     '<span><span class="pn-label">다음 문제 →</span>'
                     f'<span class="pn-title">{e(next_q["text"])}</span></span></a>')
    next_one = next_q or first_q
    if next_one:
        next_one_href = f'{r}q/{e(next_one["slug"])}/index.html'
    else:
        next_one_href = f'{r}library/index.html'

    # '바로 해 보기' — 정답 전에는 미리보기(잠금) 상태로 정적 HTML에 보이고, 정답을 고르면 바로 켜진다.
    if sibling_q:
        sibling_html = (f'<a class="btn" aria-disabled="true" href="{r}q/{e(sibling_q["slug"])}/index.html">'
                        '<span><span class="pn-label">같은 주제 다음 문제 →</span>'
                        f'<span class="pn-title">{e(sibling_q["text"])}</span></span></a>')
    else:
        sibling_html = (f'<a class="btn" aria-disabled="true" href="{r}c/{e(cat["key"])}/index.html">같은 주제 카테고리 →</a>')
    next_actions_html = f'''<section class="next-actions" id="next-actions" aria-labelledby="next-h" data-locked="true" data-genrank-source="{e(q["url_en"])}">
  <div class="sec-head"><h2 id="next-h">바로 해 보기</h2><span class="num">정답 확인 후 다음 행동 4가지</span></div>
  <p class="na-lock" id="na-lock"><span class="lock-badge">미리보기 · 잠금</span> 정답을 고르기 전에도 이 문제에서 이어지는 4가지를 미리 보여 드립니다. <strong>빈칸 보기에서 정답을 고르면 아래 버튼이 바로 켜집니다.</strong></p>
  <ol class="next-list">
    <li class="next-item">
      <span class="next-no">01</span>
      <div class="next-body">
        <button class="btn btn-primary" id="na-bookmark" type="button" aria-pressed="false" aria-disabled="true">이 문제 복습함에 담기</button>
        <p class="small">오늘 틀린 문장과 함께 이 기기에 저장됩니다(로그인 없음). <a href="{r}index.html#review-h">복습함 열기 →</a></p>
      </div>
    </li>
    <li class="next-item">
      <span class="next-no">02</span>
      <div class="next-body">
        <button class="btn" id="na-compare" type="button" aria-disabled="true">한·미 AI 1위 바로 비교 ↓</button>
        <p class="small"><a href="{e(cat["url_en"])}" target="_blank" rel="noopener">GenRank.com 미국판 카테고리</a> · <a href="{e(cat["url_ko"])}" target="_blank" rel="noopener">한국판 카테고리</a></p>
      </div>
    </li>
    <li class="next-item">
      <span class="next-no">03</span>
      <div class="next-body">
        <div class="next-btns"><a class="btn btn-primary" id="na-next" aria-disabled="true" href="{next_one_href}">다음 1문제 바로 풀기 →</a>{sibling_html}<a class="btn btn-quiet" aria-disabled="true" href="{r}library/index.html?level={e(q["level"])}">약점 난이도({e(q["level"])}) 연습 →</a></div>
        <p class="small">정답 직후 다음 1문제로 이어서 풀거나, 같은 주제·이 난이도 문제만 모아 연습합니다.</p>
      </div>
    </li>
    <li class="next-item">
      <span class="next-no">04</span>
      <div class="next-body">
        <button class="btn" id="na-copy-card" type="button" aria-disabled="true">표현 카드 복사</button>
        <p class="small">정답 문장·표현·출처(GenRank.com)를 한 번에 복사합니다.</p>
      </div>
    </li>
  </ol>
  <p class="small next-status" id="na-copy-status" role="status" aria-live="polite">정답을 고르면 위 4가지 버튼이 켜지고, 누른 결과를 여기에 알려 드립니다.</p>
  <p class="tiny">다음 행동은 모두 이 기기에서 바로 이어집니다. 원문: {gr_cite(q["url_en"], "2026-11-29 회차")}</p>
</section>
'''

    body = f'''<main id="main" class="wrap">
<p class="breadcrumb"><a href="{r}index.html">오늘의 3문제</a> / <a href="{r}c/{e(cat["key"])}/index.html">{e(cat["name_ko"])}</a> / 문제 {q["id"]:02d}</p>
<article>
<header>
  <p class="kicker">미국판 · QUESTION {q["id"]:02d} / {total} · {e(cat["name_ko"])} · {e(theme_name(meta, q["theme"]))}</p>
  <h1 lang="en">{e(q["text"])}</h1>
  <p class="lede">미국 AI 6곳이 이 질문에 답했습니다. 대표 발췌 한 편을 듣고, 빈칸에 들어갈 이름을 고르세요.</p>
  <div class="badge-line">
    <span class="tag level">{e(q["level"])}</span>
    <span class="tag">약 {fmt_sec(f["seconds"])}</span>
    <span class="tag">{f["words"]}단어</span>
    <span class="tag">미국판 2026-11-29 회차</span>
    <a class="tag tag-link" href="{e(q["url_en"])}" target="_blank" rel="noopener">GenRank.com 질문 원문 →</a>
  </div>
</header>

<div class="player">
  <div class="player-top">
    <button class="btn btn-primary" id="q-play" type="button" aria-pressed="false">{ICON_PLAY}<span id="q-play-label">듣기 ({fmt_sec(f["seconds"])})</span></button>
    <div class="speed-group" role="group" aria-label="재생 속도">
      <button class="speed-btn" type="button" data-rate="0.8" aria-pressed="false">0.8×</button>
      <button class="speed-btn" type="button" data-rate="1.0" aria-pressed="true">1.0×</button>
    </div>
    <button class="btn btn-quiet" id="script-toggle" type="button" aria-expanded="true">스크립트 가리기</button>
  </div>
  <p class="player-status" id="q-status" role="status" aria-live="polite">[듣기]를 누르면 대본이 가려지고 영어 음성이 읽어 줍니다. 필요하면 [스크립트 보기]로 대본을 볼 수 있습니다.</p>
</div>

<div class="script" id="script" data-genrank-source="{e(q["url_en"])}">
  <p class="reveal-note">듣는 중에는 대본을 가렸습니다. 필요하면 위의 [스크립트 보기]를 누르세요.</p>
  <div class="script-head"><span class="script-label">대표 발췌 · {e(f["model_name"])} ({e(f["provider"])}) · {f["words"]}단어 · 빈칸 {total_blanks}개</span></div>
  <ol class="script-lines">
    {"".join(lines_html)}
  </ol>
  <p class="tiny" style="margin-top:8px">출처: {gr_cite(q["url_en"], "2026-11-29 회차 (12월 월간 에디션)")} · AI가 생성한 답변 원문 발췌</p>
</div>

<section class="quiz" aria-labelledby="quiz-h">
  <h2 id="quiz-h">빈칸 채우기</h2>
  <p class="quiz-prompt" id="quiz-prompt">{e(q["quiz"]["prompt"])}<span class="q-ko">보기를 누르면 채점됩니다. 정답을 고르면 대본 빈칸이 채워집니다.</span></p>
  <div class="quiz-options" id="quiz-options" role="group" aria-labelledby="quiz-prompt">{options_html}</div>
  <div class="result" id="quiz-result" hidden>
    <span class="result-stamp"></span><span class="result-body"></span>
    <div class="btn-row" id="result-actions"><a class="btn btn-primary" id="result-next" href="{next_one_href}">다음 1문제 바로 풀기 →</a><a class="btn" id="result-review" href="{r}index.html#review-h" hidden>오답 복습 →</a><button class="btn" id="result-play" type="button">{ICON_PLAY}정답 문장 다시 듣기</button></div>
  </div>
  <details class="nojs-answer">
    <summary>정답과 해설 보기 (자바스크립트 없이도)</summary>
    <p><strong>정답: {q["quiz"]["correct_letter"]}. {e(q["quiz"]["answer"])}</strong></p>
    <p class="small">이 발췌에서 AI가 가장 먼저 언급한 이름입니다. 대표 발췌는 {e(f["model_name"])}의 답 원문에서 2~4문장을 규칙으로 골랐습니다.</p>
  </details>
  <div class="glossary">
    <h3>이 발췌의 표현</h3>
    {glossary_rows(f["glossary"])}
  </div>
</section>

{next_actions_html}

<section class="coda" aria-labelledby="coda-h">
  <p class="kicker">한국판 1위 비교 코다</p>
  <h2 id="coda-h">같은 카테고리, 한국 AI가 꼽은 1위는?</h2>
  <p class="coda-lead">미국판 1위와 한국판 1위가 다를 때가 있습니다. 두 순위 모두 각 에디션의 카테고리 순위입니다.</p>
  <p class="coda-source">출처: GenRank.com · 측정 주: 2026-11-29 / 2026-12-20 · {gr_cite(cat["url_en"], "2026-11-29 회차")} · {gr_cite(cat["url_ko"], "2026-12-20 주간")}</p>
  <details class="coda-spoiler" id="coda-spoiler" data-genrank-source="{e(cat["url_en"])}">
    <summary>미국판 vs 한국판 1위 비교 (정답 확인 후 열기)</summary>
    <div class="coda-versus">
      <div class="coda-side">
        <div class="side-label">미국판 GenRank.com</div>
        <div class="side-week">2026-11-29 회차 · 12월 월간 에디션</div>
        <div class="coda-top en" lang="en">{e(detail["en_cat_top"]["name"])}</div>
        <ol class="rank-list">{en_rows}</ol>
      </div>
      <div class="coda-side">
        <div class="side-label">한국판 GenRank.com</div>
        <div class="side-week">2026-12-20 주간</div>
        <div class="coda-top ko-name">{e(detail["ko_cat_top"]["name"])}</div>
        <ol class="rank-list">{ko_rows}</ol>
      </div>
    </div>
    <p class="coda-note">미국판과 한국판은 서로 다른 지수입니다. 한국판은 같은 카테고리의 2026-12-20(일) 주간 순위이며, 질문별 한국어 답변 대조가 아닙니다. · {gr_cite(cat["url_ko"], "2026-12-20 주간")} · {gr_cite(cat["url_en"], "2026-11-29 회차")}</p>
  </details>
</section>

<section class="rule-top" aria-labelledby="clips-h">
  <div class="sec-head"><h2 id="clips-h">AI 6곳 답변 나란히 비교</h2><span class="num">{len(q["clips"])}편 / {q["clips_total"]}곳</span></div>
  <p class="tiny">출처: GenRank.com · {gr_cite(q["url_en"], "2026-11-29 회차")} — 발췌 원문은 아래 접힌 상자 안에 있습니다.</p>
  <details class="clips-spoiler" id="clips-spoiler">
    <summary>AI 6곳 답변 나란히 비교 (정답 확인 후 열기 권장)</summary>
    <p class="clips-spoiler-note">다른 AI의 답에는 정답 이름이 그대로 나올 수 있습니다. 보기를 고른 뒤 펼쳐 보세요.</p>
    {clip_compare}
    <ul class="clip-list">{"".join(clip_rows)}</ul>
    <p class="tiny">문장은 API가 돌려준 response_text 원문에서 규칙으로 고른 2~4문장 발췌입니다. 표 형식 등으로 쓰인 일부 답은 발췌하지 못해 빠졌습니다. 발췌마다 GenRank.com 질문 페이지 링크와 측정 주를 붙였습니다.</p>
  </details>
</section>

<nav class="prev-next" aria-label="이전·다음 문제">{prev_html}{next_html}</nav>
</article>
</main>
'''

    # Q-data (클라이언트용, 내부 점수 제외)
    clips_public = []
    for c in q["clips"]:
        clips_public.append({
            "model_id": c["model_id"], "model_name": c["model_name"], "provider": c["provider"],
            "weight": c.get("weight"), "sentences": c["sentences"], "words": c["words"],
            "seconds": c["seconds"], "answer_entity": c.get("answer_entity"),
            "mentioned": c.get("mentioned", []), "has_entity": c.get("has_entity", False),
            "source_url": c["source_url"], "week_label": c["week_label"],
            "citations": c.get("citations", []), "glossary": c.get("glossary", []),
        })
    payload = {
        "question": {
            "id": q["id"], "slug": q["slug"], "text": q["text"], "category": q["category"],
            "category_name_en": q["category_name_en"], "category_name_ko": q["category_name_ko"],
            "theme": q["theme"], "level": q["level"], "url_en": q["url_en"],
            "week_en": q["week_en"], "week_label_en": q["week_label_en"],
            "featured": q["featured"], "quiz": q["quiz"], "coda": q["coda"],
            "clips_total": q["clips_total"],
        },
        "clips": clips_public,
        "answerLine": ans_line,
        "url": f"q/{q['slug']}/index.html",
        "weekLabel": "2026-11-29 회차",
    }
    extra = inline_json(payload, "q-data")

    title = f'{q["text"]} — They said | 미국 AI 답변 원문 듣기 · 2026년 12월 에디션'
    desc = (f'미국 AI 6곳이 “{q["text"]}”에 답한 영어 원문을 2~4문장 발췌해 듣고, '
            f'빈칸에 들어갈 이름을 고르는 3분 영어 듣기. {q["category_name_ko"]} · {q["level"]} · '
            f'측정 주 2026-11-29 회차(12월 월간 에디션) · 출처: GenRank.com')
    jsonld = {
        "@context": "https://schema.org", "@type": "Article",
        "headline": f'{q["text"]} — They said',
        "inLanguage": "ko",
        "isBasedOn": q["url_en"],
        "datePublished": "2026-12-26",
        "dateModified": "2026-12-26",
        "author": {"@type": "Organization", "name": "They said"},
        "publisher": {"@type": "Organization", "name": "They said"},
        "description": desc,
    }
    doc = page_shell(
        title=title, desc=desc, path=f"q/{q['slug']}/index.html", depth=depth, section="library",
        meta=meta, body=body, og_img=f"/assets/og/q-{q['slug']}.png", og_type="article",
        extra_jsonld=jsonld, page_id="question", extra_scripts=extra,
    )
    out = DIST / "q" / q["slug"] / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")


def build_category(meta, cat, qs_by_slug, weekly=None):
    depth = 2  # c/<key>/index.html
    r = rel(depth)
    en_rows = rank_rows(cat["rankings_en"], "2026-11-29 회차 (12월 월간 에디션)", "en")
    ko_rows = rank_rows(cat["rankings_ko"], "2026-12-20 주간", "ko")
    qrows = []
    for slug in cat["questions"]:
        q = qs_by_slug[slug]
        f = q["clips"][q["featured"]]
        qrows.append(
            f'<li data-genrank-source="{e(q["url_en"])}"><a href="{r}q/{e(slug)}/index.html"><span class="q-en" lang="en">{e(q["text"])}</span>'
            f'<span class="q-side"><span class="tag level">{e(q["level"])}</span> {fmt_sec(f["seconds"])} →</span></a>'
            f'<span class="q-src">출처: {gr_cite(q["url_en"], "2026-11-29 회차")}</span></li>'
        )
    weekly_cat = ""
    if weekly and (weekly.get("category") or {}).get("key") == cat["key"]:
        wk = weekly["week_start"]
        wk_rows = "".join(
            f'<li class="rank-item" data-genrank-source="{e(x["url"])}"><span class="rank-num">{x["rank"]}</span>'
            f'<div class="rank-body"><div class="rank-name"><a href="{e(x["url"])}" target="_blank" rel="noopener">{e(x["name"])}</a></div>'
            f'<div class="rank-meta"><span class="rank-score">점수 {x["score"]:.1f}</span>'
            f'<span class="rank-src">{x["rank_change"]} · 출처: {gr_cite(x["url"], wk + " 주간")}</span></div></div></li>'
            for x in (weekly.get("ranking_rows") or [])[:3]
        )
        weekly_cat = f'''<section aria-labelledby="rk-new" class="weekly-cat">
  <div class="sec-head"><h2 id="rk-new">이번 주 새 순위 미리보기</h2><span class="num">{e(wk)} 주간 · 방법론 v{e(weekly.get("methodology_version") or "-")}</span></div>
  <p class="small">이 주제는 <strong>{e(wk)} 주간</strong> 응답을 이미 받아 두어 새 순위를 먼저 보여 드립니다. 아래 미국판·한국판 비교 순위는 이번 에디션 기준({e(weekly.get("previous_week"))} 주간)입니다.</p>
  <ol class="rank-list">{wk_rows}</ol>
  <p class="tiny">출처: {gr_cite(weekly["category"]["url"], wk + " 주간")} · {gr_cite("https://www.genrank.com/ko-kr/q/instant-noodles-ready-meals-ko", wk + " 주간")}</p>
</section>'''
    theme = theme_name(meta, cat["theme"])
    body = f'''<main id="main" class="wrap">
<p class="breadcrumb"><a href="{r}index.html">오늘의 3문제</a> / 주제</p>
<p class="kicker">카테고리 · {e(theme)}</p>
<h1><span lang="en">{e(cat["name_en"])}</span><span style="display:block;font-family:var(--sans);font-size:.62em;font-weight:700;margin-top:4px">{e(cat["name_ko"])}</span></h1>
<p class="lede">이 주제에서 GenRank.com 미국판 2026-11-29 회차(12월 월간 에디션) 카테고리 순위에 오른 5곳과, AI 6곳에 물어본 질문 {len(cat["questions"])}개를 담았습니다.</p>

<section aria-labelledby="rk-en">
  <div class="sec-head"><h2 id="rk-en">미국판 카테고리 순위</h2><span class="num">2026-11-29 회차</span></div>
  <ol class="rank-list">{en_rows}</ol>
  <p class="tiny">측정 주: 2026-11-29 회차 (12월 월간 에디션) · 출처: {gr_cite(cat["url_en"], "2026-11-29 회차")}</p>
</section>

<section aria-labelledby="rk-ko">
  <div class="sec-head"><h2 id="rk-ko">한국판 카테고리 순위</h2><span class="num">2026-12-20 주간</span></div>
  <ol class="rank-list">{ko_rows}</ol>
  <p class="tiny">측정 주: 2026-12-20 주간 · 출처: {gr_cite(cat["url_ko"], "2026-12-20 주간")}</p>
</section>

{weekly_cat}

<section aria-labelledby="qs-h">
  <div class="sec-head"><h2 id="qs-h">이 주제의 영어 듣기 문제</h2><span class="num">{len(cat["questions"])}문제</span></div>
  <ul class="q-link-list">{''.join(qrows)}</ul>
</section>

<p class="tiny">순위는 AI가 많이·먼저 언급한 정도를 점수화한 것이며 품질이나 판매 순위가 아닙니다. 미국판과 한국판은 서로 다른 지수입니다. 출처: GenRank.com</p>
</main>
'''
    title = f'{cat["name_en"]} ({cat["name_ko"]}) — They said | GenRank.com 2026년 12월 에디션'
    desc = (f'{cat["name_ko"]}({cat["name_en"]}) 카테고리에서 미국 AI가 가장 많이 꼽은 5곳과 '
            f'한국판 상위 3곳, 관련 영어 듣기 문제 {len(cat["questions"])}개. '
            f'미국판 2026-11-29 회차 · 한국판 2026-12-20 주간 · 출처: GenRank.com')
    jsonld = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "name": f'{cat["name_en"]} — They said', "inLanguage": "ko",
        "isBasedOn": cat["url_en"], "description": desc,
    }
    doc = page_shell(
        title=title, desc=desc, path=f"c/{cat['key']}/index.html", depth=depth, section="library",
        meta=meta, body=body, og_img=f"/assets/og/c-{cat['key']}.png", extra_jsonld=jsonld, page_id="category",
    )
    out = DIST / "c" / cat["key"] / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return doc


# ───────────────────────── 30초 예측 게임: 누가 1위라 말했을까? ─────────────────────────
# 60개 듣기 문제의 정답 이름이 나오지 않는 주제 3개만 골라 스포일러 0 (audit_spoiler.py 가 검사한다).
PREDICT_ROUNDS = [
    ("products-beauty-suncare",
     "미국 AI 6곳(미국판 2026-11-29 회차)이 '선케어·자외선 차단제'에서 1위로 꼽은 제품은?",
     "그럼 한국 AI(한국판 2026-12-20 주간)가 같은 주제에서 1위로 꼽은 제품은?"),
    ("products-food-snacks",
     "미국 AI 6곳(미국판 2026-11-29 회차)이 '스낵·과자'에서 1위로 꼽은 제품은?",
     "그럼 한국 AI(한국판 2026-12-20 주간)가 같은 주제에서 1위로 꼽은 제품은?"),
    ("products-health-sleep",
     "미국 AI 6곳(미국판 2026-11-29 회차)이 '수면 용품'에서 1위로 꼽은 제품은?",
     "그럼 한국 AI(한국판 2026-12-20 주간)가 같은 주제에서 1위로 꼽은 제품은?"),
]


def _predict_options(cat, stage):
    """4지선다 — 정답(1위) + 같은 주제 상위 + 반대편 1위, 결정적 순서."""
    en = [x["name"] for x in cat["rankings_en"]]
    ko = [x["name"] for x in cat["rankings_ko"]]
    if stage == "us":
        raw = en[:3] + ko[:1]
    else:
        raw = ko[:3] + en[:1]
    opts = []
    for x in raw:
        if x and x not in opts:
            opts.append(x)
    return sorted(opts, key=lambda s: fnv1a("predict|" + s))


def build_predict(meta, categories, questions):
    depth = 1  # predict/index.html
    r = rel(depth)
    cat_by_key = {c["key"]: c for c in categories}
    by_slug = {q["slug"]: q for q in questions}
    rounds_html = []
    n_stages = 0
    for ri, (key, q_us, q_ko) in enumerate(PREDICT_ROUNDS, 1):
        c = cat_by_key.get(key)
        if not c:
            continue
        en_list, ko_list = c["rankings_en"], c["rankings_ko"]
        qlist = [by_slug[s] for s in (c.get("questions") or []) if s in by_slug]
        stages_html = []
        for si, (stage, qtext, ranking, other, week_label) in enumerate((
            ("us", q_us, en_list, ko_list, "미국판 2026-11-29 회차 (12월 월간 에디션)"),
            ("ko", q_ko, ko_list, en_list, "한국판 2026-12-20 주간"),
        ), 1):
            opts = _predict_options(c, stage)
            ans = ranking[0]["name"]
            n_stages += 1
            opt_html = "".join(
                f'<button class="pg-opt" type="button" data-letter="{letter}"><span class="letter" aria-hidden="true">{letter}</span><span class="pg-opt-text">{e(name)}</span></button>'
                for letter, name in zip("ABCD", opts)
            )
            rank_html = rank_rows(ranking, week_label, stage)
            side = "미국판 GenRank.com" if stage == "us" else "한국판 GenRank.com"
            side_url = c["url_en"] if stage == "us" else c["url_ko"]
            stage_label = "1단 · 미국판 1위 예측" if stage == "us" else "2단 · 한국판 1위 예측"
            other_in_rank = next((x for x in ranking if x["name"] == other[0]["name"]), None)
            other_note = (f'반대편 1위 {other[0]["name"]}는 이 순위 {other_in_rank["rank"]}위' if other_in_rank
                          else f'반대편 1위 {other[0]["name"]}는 이 순위에 없음')
            reveal_summary = (f'{stage_label} 정답과 {"미국판 1~5위" if stage == "us" else "한국판 1~3위"} 보기 (예측 후 열기)')
            stages_html.append(f'''<div class="pg-stage" data-round="{ri}" data-stage="{stage}" data-answer="{e(ans)}">
  <p class="pg-stage-label">{stage_label}</p>
  <p class="pg-q">{e(qtext)}</p>
  <div class="pg-options" role="group" aria-label="{stage_label} 보기 {len(opts)}개">{opt_html}</div>
  <p class="pg-status" role="status" aria-live="polite">보기를 고르면 정답과 순위가 열립니다.</p>
  <details class="pg-reveal" id="pg-reveal-{ri}-{stage}">
    <summary>{e(reveal_summary)}</summary>
    <p class="pg-answer">정답: <strong>{e(ans)}</strong> — {e(side)} 1위 · {other_note}</p>
    <ol class="rank-list">{rank_html}</ol>
    <p class="tiny">출처: {gr_cite(side_url, week_label)}</p>
  </details>
</div>''')
        qlinks = " · ".join(
            f'<a href="{r}q/{e(q["slug"])}/index.html">듣기 문제: {e(q["text"])} →</a>' for q in qlist
        )
        rounds_html.append(f'''<section class="pg-round" id="pg-round-{ri}" aria-labelledby="pg-h-{ri}">
  <div class="sec-head"><h2 id="pg-h-{ri}">ROUND {ri} · {e(c["name_ko"])}</h2><span class="num">{e(c["name_en"])}</span></div>
  {stages_html[0]}
  {stages_html[1]}
  <p class="pg-round-links"><a href="{r}c/{e(c["key"])}/index.html">카테고리 비교 →</a> · {gr_cite(c["url_en"], "2026-11-29 회차")} · {gr_cite(c["url_ko"], "2026-12-20 주간")}{(" · " + qlinks) if qlinks else ""}</p>
</section>''')

    body = f'''<main id="main" class="wrap">
<p class="kicker">30초 예측 게임 · 미국 AI vs 한국 AI</p>
<h1>누가 1위라 말했을까?</h1>
<p class="one-line">같은 주제, 미국 AI가 고른 1위와 한국 AI가 고른 1위를 맞혀 보세요.</p>
<p class="lede">미국판 GenRank.com 2026-11-29 회차(12월 월간 에디션)의 AI 6곳과 한국판 2026-12-20 주간의 AI가 같은 주제에서 1위로 꼽은 이름을 4지선다로 예측합니다. 3개 주제 × 2단(미국판 → 한국판) = 6번. 고르기 전에는 정답이 접혀 있고, 고르는 즉시 맞힘 여부와 실제 순위가 열립니다.</p>
<div class="pg-top">
  <p class="pg-score" id="pg-score" role="status" aria-live="polite">맞힌 예측 0 / {n_stages}</p>
  <p class="small">정답과 순위는 [정답 보기] 접힌 상자 안에 있습니다. 자바스크립트를 끄고 열어도 <code>details</code>로 그대로 풀 수 있습니다.</p>
</div>
{"\n".join(rounds_html)}
<div class="callout green pg-complete" id="pg-complete" hidden>
  <p><strong>{n_stages}번 예측을 마쳤습니다.</strong> <span id="pg-final">맞힌 예측 0 / {n_stages}</span></p>
  <div class="btn-row"><a class="btn" href="{r}index.html#today-h">오늘의 3문제 듣기 →</a><a class="btn btn-quiet" href="{r}library/index.html">전체 60문제</a></div>
</div>
<p class="tiny">출처: <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com</a> 미국판 2026-11-29 회차(12월 월간 에디션) · 한국판 2026-12-20 주간. 순위는 AI가 많이·먼저 언급한 정도를 점수화한 것이며 품질·판매 순위가 아닙니다. 게임 주제 3개는 듣기 문제 60개의 정답 이름이 겹치지 않는 주제에서 골랐습니다(스포일러 0).</p>
</main>
'''
    title = "누가 1위라 말했을까? — 미국 AI vs 한국 AI 1위 예측 게임 | They said"
    desc = ("미국판 GenRank.com 2026-11-29 회차 AI 6곳과 한국판 2026-12-20 주간 AI가 같은 주제에서 1위로 꼽은 이름을 맞히는 "
            "30초 예측 게임. 3개 주제 · 6번 예측 · 정답과 순위는 접힌 상자에 · 출처: GenRank.com")
    jsonld = {"@context": "https://schema.org", "@type": "WebPage",
              "name": "누가 1위라 말했을까? — They said", "inLanguage": "ko", "description": desc}
    doc = page_shell(
        title=title, desc=desc, path="predict/index.html", depth=depth, section="predict", meta=meta,
        body=body, og_img="/assets/og/predict.png", extra_jsonld=jsonld, page_id="predict",
    )
    (DIST / "predict").mkdir(parents=True, exist_ok=True)
    (DIST / "predict" / "index.html").write_text(doc, encoding="utf-8")


def build_library(meta, categories, questions):
    depth = 1
    r = rel(depth)
    qs_by_slug = {q["slug"]: q for q in questions}
    blocks = []
    for c in categories:
        items = []
        for slug in c["questions"]:
            q = qs_by_slug[slug]
            f = q["clips"][q["featured"]]
            search = f'{q["text"]} {c["name_ko"]} {c["name_en"]} {theme_name(meta, q["theme"])} {slug}'.lower()
            items.append(
                f'<li class="q-item" data-slug="{e(slug)}" data-level="{e(q["level"])}" data-search="{e(search)}" data-genrank-source="{e(q["url_en"])}">'
                f'<a href="{r}q/{e(slug)}/index.html"><span class="q-en" lang="en">{e(q["text"])}</span>'
                f'<span class="q-side"><span class="tag level">{e(q["level"])}</span> {fmt_sec(f["seconds"])} →</span></a>'
                f'<span class="q-src">출처: {gr_cite(q["url_en"], "2026-11-29 회차")}</span></li>'
            )
        blocks.append(
            f'<section class="cat-block" data-cat="{e(c["key"])}"><h3><a href="{r}c/{e(c["key"])}/index.html">{e(c["name_en"])}</a>'
            f'<span class="cat-ko">{e(c["name_ko"])}</span></h3>'
            f'<ul class="q-link-list">{"".join(items)}</ul>'
            f'<p class="cat-src">출처: {gr_cite(c["url_en"], "2026-11-29 회차")} · {gr_cite(c["url_ko"], "2026-12-20 주간")}</p></section>'
        )
    body = f'''<main id="main" class="wrap">
<p class="kicker">에디션 전체</p>
<h1>전체 60문제</h1>
<p class="lede">30개 주제, 60문제. 모두 미국판 <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com</a> 2026-11-29 회차(12월 월간 에디션)의 AI 답변 원문 발췌입니다. 284편의 발췌가 각 문제 페이지에 있고, 주제마다 GenRank.com 카테고리·질문 원문 링크를 붙였습니다.</p>
<div class="search-box">
  <label for="lib-search">문제·주제 검색</label>
  <input id="lib-search" type="search" placeholder="예: coffee, 라면, 스마트폰" autocomplete="off">
</div>
<div class="pref-group" role="group" aria-label="난이도 선택" style="margin-bottom:10px">
  <span class="pref-label">난이도</span>
  <button class="chip lib-level" type="button" data-level="all" aria-pressed="true">전체</button>
  <button class="chip lib-level" type="button" data-level="A2" aria-pressed="false">A2</button>
  <button class="chip lib-level" type="button" data-level="B1" aria-pressed="false">B1</button>
  <button class="chip lib-saved" type="button" data-saved="1" aria-pressed="false">복습함(저장)만</button>
</div>
<p class="list-count" id="lib-count">60문제 중 60문제</p>
<div class="cat-grid" id="lib-list">{"".join(blocks)}</div>
<p class="tiny">난이도(A2·B1)는 발췌 문장의 평균 길이·긴 단어 비율·숫자 개수로 규칙을 정해 붙인 자체 표시입니다. 빈 결과 안내는 필터 결과가 0개일 때만 app.js가 화면에 만듭니다. 출처: GenRank.com</p>
</main>
'''
    title = "전체 60문제 — They said | GenRank.com 미국판 AI 답변 원문 영어 듣기"
    desc = ("미국판 GenRank.com 2026년 12월 에디션(2026-11-29 회차)에서 고른 30개 주제 60문제. "
            "음식·주방·테크·뷰티·여행·앱·운동 주제의 AI 답변 원문 발췌 듣기. 출처: GenRank.com")
    jsonld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "전체 60문제 — They said", "inLanguage": "ko"}
    doc = page_shell(
        title=title, desc=desc, path="library/index.html", depth=depth, section="library", meta=meta,
        body=body, og_img="/assets/og/home.png", extra_jsonld=jsonld, page_id="library",
    )
    (DIST / "library").mkdir(parents=True, exist_ok=True)
    (DIST / "library" / "index.html").write_text(doc, encoding="utf-8")


def build_edition(meta, categories, questions, weekly=None):
    depth = 2  # w/2026-12/index.html
    r = rel(depth)
    counts = meta["counts"]
    en_run = meta.get("en_run") or {}
    ko_run = meta.get("ko_run") or {}
    # 모델 패널 (모든 질문의 가중치 메타에서 한 번씩)
    seen = {}
    for q in questions:
        for c in q["clips"]:
            w = c.get("weight")
            if isinstance(w, (int, float)) and c["model_name"] not in seen:
                seen[c["model_name"]] = (c["provider"], w)
    panel_rows = "".join(
        f'<tr><th>{e(name)}</th><td>{e(prov)} · 가중치 {round(w * 100)}%</td></tr>'
        for name, (prov, w) in sorted(seen.items(), key=lambda kv: -kv[1][1])
    )
    catrows = "".join(
        f'<li class="cat-row" data-genrank-source="{e(c["url_en"])}"><a href="{r}c/{e(c["key"])}/index.html"><span class="q-en" lang="en">{e(c["name_en"])}</span>'
        f'<span class="q-side">{e(c["name_ko"])} →</span></a>'
        f'<p class="cat-src">출처: {gr_cite(c["url_en"], "2026-11-29 회차")} · {gr_cite(c["url_ko"], "2026-12-20 주간")}</p></li>'
        for c in categories
    )
    weekly_edition = ""
    if weekly:
        w_rows = "".join(
            f'<li data-genrank-source="{e(x["url"])}"><strong>{x["rank"]}위 {e(x["name"])}</strong> '
            f'({x["score"]:.1f} · {e(x["rank_change"])}) · {gr_cite(x["url"], weekly["week_start"] + " 주간")}</li>'
            for x in (weekly.get("ranking_rows") or [])[:3]
        )
        weekly_edition = f'''<section>
  <div class="sec-head"><h2>이번 주 실제 변화 ({e(weekly["previous_week"])} → {e(weekly["week_start"])})</h2><span class="num">한국판 주간 · 방법론 v{e(weekly.get("methodology_version") or "-")}</span></div>
  <p class="small">새 주간 회차에서 이미 받아 둔 API 응답으로 확인한 변화입니다. 30개 주제 전체 갱신은 다음 자동 갱신에서 반영됩니다.</p>
  <ul class="wk-movers">{w_rows}</ul>
  <p class="tiny">출처: {gr_cite(weekly["category"]["url"], weekly["week_start"] + " 주간")}</p>
</section>'''
    body = f'''<main id="main" class="wrap">
<p class="kicker">에디션 기록</p>
<h1>2026년 12월 에디션</h1>
<p class="lede">미국판 <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com</a>의 2026-11-29 회차(월간) 답변 원문을 담은 에디션입니다. 한국판 코다는 <a href="https://www.genrank.com/ko-kr" target="_blank" rel="noopener">한국판 GenRank.com</a>의 2026-12-20 주간 순위를 씁니다. 30개 주제·60문제·284편 발췌에서 계산한 발견 5개는 <a href="{r}index.html#facts">홈의 '데이터에서 새로 찾은 사실'</a>에 있습니다.</p>

<section>
  <div class="sec-head"><h2>회차 정보</h2><span class="num">2026-12</span></div>
  <table class="data-table">
    <tr><th>미국판(en)</th><td>2026-11-29 회차 · 월간 에디션 · 방법론 v{meta.get("en_methodology") or "-"} · 회차 상태 <strong>{e(en_run.get("status") or "completed")}</strong> · 질문 {en_run.get("questions_completed") or "-"} / {en_run.get("questions_total") or "-"} 완료 · 출처: GenRank.com</td></tr>
    <tr><th>한국판(ko)</th><td>2026-12-20 주간 · 방법론 v{meta.get("ko_methodology") or "-"} · 회차 상태 <strong>{e(ko_run.get("status") or "completed")}</strong> · 질문 {ko_run.get("questions_completed") or "-"} / {ko_run.get("questions_total") or "-"} 완료 · 출처: GenRank.com</td></tr>
    <tr><th>다음 미국판 에디션</th><td>2027년 1월 말 예정 (월간) · 화면의 모든 문제는 2026-11-29 회차로 고정</td></tr>
    <tr><th>담은 자료</th><td>카테고리 {counts["categories"]}개 · 질문 {counts["questions"]}개 · 답변 발췌 {counts["clips"]}편</td></tr>
    <tr><th>수집 시각</th><td>{e(meta.get("fetched_at_kst") or "2026-12-26")} KST · API v2 · 출처: GenRank.com</td></tr>
  </table>
</section>

<section>
  <div class="sec-head"><h2>미국판 AI 패널 (6곳)</h2><span class="num">가중치</span></div>
  <table class="data-table">{panel_rows}</table>
  <p class="tiny">가중치는 GenRank.com이 공개한 미국판 패널 기준입니다. 점수 계산은 GenRank.com이 하며, They said는 발췌만 합니다.</p>
</section>

<section>
  <div class="sec-head"><h2>이번 에디션 주제 30개</h2><span class="num">카테고리 · GenRank.com 링크</span></div>
  <ul class="q-link-list">{catrows}</ul>
  <p class="tiny">줄마다 GenRank.com 미국판(2026-11-29 회차)·한국판(2026-12-20 주간) 카테고리 페이지로 가는 링크를 달았습니다. 출처: GenRank.com</p>
</section>

{weekly_edition}

<p class="tiny">미국판 지수는 월간 에디션으로 운영됩니다. 새 에디션이 나오면 빌드 스크립트가 회차별 캐시(<code>weeks/{{week}}/</code>)를 받아 다시 정적 생성합니다. 이 사이트의 런타임은 GenRank API를 호출하지 않습니다.</p>
</main>
'''
    title = "2026년 12월 에디션 (2026-11-29 회차) — They said"
    desc = ("They said 2026년 12월 에디션: 미국판 GenRank.com 2026-11-29 회차(월간) · 방법론 v5.1, "
            "한국판 2026-12-20 주간. 카테고리 30개, 질문 60개, AI 답변 발췌 284편. 출처: GenRank.com")
    jsonld = {"@context": "https://schema.org", "@type": "WebPage", "name": "2026년 12월 에디션 — They said", "inLanguage": "ko"}
    doc = page_shell(
        title=title, desc=desc, path="w/2026-12/index.html", depth=depth, section="edition", meta=meta,
        body=body, og_img="/assets/og/home.png", extra_jsonld=jsonld, page_id="edition",
    )
    (DIST / "w" / "2026-12").mkdir(parents=True, exist_ok=True)
    (DIST / "w" / "2026-12" / "index.html").write_text(doc, encoding="utf-8")


def build_about(meta, questions, discoveries=None, weekly=None):
    depth = 1
    r = rel(depth)
    counts = meta["counts"]
    facts = (discoveries or {}).get("facts") or []
    facts_about = "".join(
        f'<li class="about-fact"><a href="{r}index.html#fact-{e(x["id"])}"><strong>{e(x["title"])}</strong></a>'
        f'<span class="about-fact-stat">{e(x["stat"])}</span>'
        f'<span class="about-fact-src">근거: {e(x["evidence"])}</span></li>'
        for x in facts
    )
    body = f'''<main id="main" class="wrap">
<p class="kicker">자료와 방법</p>
<h1>They said는 무엇인가요</h1>
<p class="one-line">미국 AI 6곳이 'best'를 말할 때 쓴 진짜 영어 문장으로, 하루 3분 듣기.</p>
<p class="lede">미국판 <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com</a>(2026년 12월 에디션 · 2026-11-29 회차)에 올라온 “What are the best…” 질문과 AI 6곳의 답변 원문(response_text)에서 2~4문장을 그대로 발췌해, 듣고 빈칸을 고르고 한국판 1위와 비교하는 학습 쪽지입니다. 데이터를 보여 주는 곳마다 <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com 질문·카테고리 원문</a> 링크를 답니다.</p>

<section>
  <div class="sec-head"><h2>누가, 언제, 왜</h2><span class="num">01</span></div>
  <p><strong>누가</strong> 영어 A2→B1을 목표로 하는 취준생·직장인, 영어 듣기를 매일 조금씩 하고 싶은 사람.</p>
  <p><strong>언제</strong> 아침 지하철 8시, 이어폰을 꽂고 3문제(약 3분). 자기 전에는 어제 틀린 문장 한두 개.</p>
  <p><strong>왜</strong> 교과서 문장이 아니라, 실제로 미국에서 쓰이는 AI 추천 답변의 영어 원문을 듣기 위해서입니다. “best coffee는 이렇게 말한다”는 호기심으로 시작합니다.</p>
</section>

<section class="rule-top">
  <div class="sec-head"><h2>쓰는 법</h2><span class="num">02</span></div>
  <p><strong>1. 듣기.</strong> 문제 페이지에서 [듣기]를 누르면 대본이 가려지고 브라우저 영어 음성(en-US)이 대표 발췌를 읽습니다. 속도는 0.8× / 1.0×.</p>
  <p><strong>2. 빈칸 고르기.</strong> 대본의 빈칸에 들어갈 이름을 보기 3개에서 고릅니다. 틀리면 정답 문장이 이 기기의 복습함에 담깁니다.</p>
  <p><strong>3. 바로 해 보기.</strong> 정답을 고르면 결과 줄에 <strong>다음 1문제 바로 풀기</strong>·(틀렸을 때) <strong>오답 복습</strong>이 바로 붙고, <strong>바로 해 보기</strong> 패널이 열립니다 — 이 문제를 복습함에 담기, 한·미 1위 바로 비교, 다음 1문제 / 같은 주제·이 난이도 연습, 표현 카드 복사 중에서 고르면 됩니다. 아래 <strong>AI 6곳 답변 나란히 비교</strong> 표에서 각 AI가 먼저 꼽은 이름·분량·GenRank.com 원문을 한눈에 비교합니다.</p>
  <p><strong>4. 뜻과 코다.</strong> 발췌에 나온 표현의 짧은 뜻을 확인하고, 같은 카테고리의 한국판 GenRank.com 1위(2026-12-20 주간)와 비교합니다. 정답 직후의 <strong>바로 해 보기</strong>(복습함 저장 · 한·미 1위 비교 · 다음 문제/난이도 연습 · 표현 카드 복사)는 정답 전에는 잠금 미리보기로 보이고, 정답을 고르면 켜집니다.</p>
  <p><strong>5. 30초 예측 게임.</strong> <a href="{r}predict/index.html">누가 1위라 말했을까?</a>에서 미국 AI와 한국 AI가 같은 주제(선케어 · 스낵 · 수면 용품)에서 1위로 꼽은 이름을 4지선다로 6번 예측합니다. 정답과 순위는 접힌 상자에 있고 보기를 고르면 바로 열립니다. 게임 주제 3개는 듣기 문제 60개의 정답 이름과 겹치지 않는 주제만 골랐습니다.</p>
  <p>홈에서는 난이도(A2·B1)와 주제를 고르고, 날짜마다 다른 3문제를 받습니다. 오늘 푼 문제·틀린 문장·복습함에 담은 문제는 기기(localStorage)에만 저장되며 로그인·서버 전송이 없습니다.</p>
</section>

<section class="rule-top">
  <div class="sec-head"><h2>데이터에서 새로 찾은 사실</h2><span class="num">02-B</span></div>
  <p>같은 발췌와 순위 데이터에서 코드로 계산한 사실 5개를 <a href="{r}index.html#facts">홈 첫 화면</a>에 카드로 보여 줍니다. 각 카드에는 계산 근거와 해당 문제·GenRank.com 원문 링크가 붙어 있습니다.</p>
  <ul class="about-facts">{facts_about}</ul>
  <p class="tiny">계산 코드: <code>scripts/discoveries.py</code> — dataset.json 입력, 수기 입력 0건. 출처: <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com</a></p>
</section>

<section class="rule-top">
  <div class="sec-head"><h2>이번 주 실제 변화 (v4)</h2><span class="num">02-C</span></div>
  <p>한국판 <strong>2026-12-27 주간</strong>(방법론 v7.3)이 완료되어, 이미 저장해 둔 API 응답으로 확인한 변화를 홈·라면 카테고리·에디션 페이지에 먼저 보여 줍니다(라면·간편식 순위 1개 주제 + 라면 질문 3개 응답). 30개 주제 전체는 다음 자동 갱신에서 반영됩니다.</p>
  <p class="small">계산 코드: <code>scripts/derive_weekly_update.py</code> → <code>data/they-said/weekly-update.json</code>. 출처: <a href="https://www.genrank.com/ko-kr/c/products-food-instant" target="_blank" rel="noopener">GenRank.com 한국판 라면 및 간편식</a> · <a href="https://www.genrank.com/ko-kr/q/food-instant-best-diet-meal" target="_blank" rel="noopener">라면 질문 원문</a></p>
</section>

<section class="rule-top">
  <div class="sec-head"><h2>데이터와 방법</h2><span class="num">03</span></div>
  <table class="data-table">
    <tr><th>API</th><td><code>GET /categories?language=en · ko</code> (limit=1000) — 카테고리 key 확인 (캐시 재사용)</td></tr>
    <tr><th>API</th><td><code>GET /categories/{{key}}/rankings?language=en&amp;week=2026-11-29&amp;limit=5</code> — 30개 카테고리</td></tr>
    <tr><th>API</th><td><code>GET /categories/{{key}}/questions?language=en&amp;limit=5</code> — 질문 목록 30개 카테고리</td></tr>
    <tr><th>API</th><td><code>GET /categories/{{key}}/rankings?language=ko&amp;week=2026-12-20&amp;limit=3</code> — 한국판 코다 30개 카테고리</td></tr>
    <tr><th>API</th><td><code>GET /questions/results?language=en&amp;slugs=…</code> — 60개 질문의 모델별 답변 원문 (2회 요청, 50+10)</td></tr>
    <tr><th>회차 확인</th><td>캐시해 둔 <code>/runs?language=en</code> · <code>/runs?language=ko</code> — 회차·방법론 버전 확인</td></tr>
  </table>
  <p class="small" style="margin-top:10px">Base URL: <code>https://www.genrank.com/api/v2</code> · 전부 GET · 인증은 빌드 환경변수(<code>GENRANK_API_KEY</code>). 빌드 스크립트(<code>scripts/fetch_genrank.py</code>)만 GenRank API를 부릅니다. API 키는 환경변수에서만 읽고 저장소·화면·빌드 결과에 남기지 않습니다. 완성된 정적 페이지는 런타임에 API를 호출하지 않습니다.</p>
  <p class="small"><strong>자동 갱신:</strong> GitHub Actions <code>.github/workflows/refresh-data.yml</code> — 매주 월요일 03:00 UTC(12:00 KST)와 수동 실행(<code>workflow_dispatch</code>) 때 <code>secrets.GENRANK_API_KEY</code>가 설정돼 있으면 <code>/runs</code>로 새 회차를 확인하고, 회차별 캐시(<code>weeks/{{week_start}}/{{lang}}/...</code>)에 <strong>새 회차 폴더로 받아</strong> <code>derive_dataset.py</code> → <code>build.py</code> → 스포일러 감사 게이트 → 커밋·배포를 실행합니다. <code>fetch_genrank.py</code>는 같은 회차 파일만 재사용하고 회차가 다르면 새로 받습니다(<code>--latest</code>·<code>--week-start</code>·<code>--force</code> 지원). 키가 없으면 실패하지 않고 기존 자료를 그대로 두며 안내 로그만 남깁니다. 일요일 KST는 API 한도가 10/분·100/일이라 151건이 드는 전체 수집을 할 수 없고 새 한국판 회차도 일요일 밤~월요일에 완료되므로 월요일 12:00 KST에 돌립니다.</p>
  <p class="small">화면에 보이는 데이터 원문: <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com 미국판 2026년 12월 에디션</a> · <a href="https://www.genrank.com/ko-kr" target="_blank" rel="noopener">한국판 2026-12-20 주간</a> · <a href="https://www.genrank.com/en-us/q/coffee-brands" target="_blank" rel="noopener">질문 원문 예시</a> · <a href="https://www.genrank.com/en-us/c/products-food-coffee" target="_blank" rel="noopener">카테고리 순위 예시</a></p>
</section>

<section class="rule-top">
  <div class="sec-head"><h2>자체 계산으로 붙인 표시</h2><span class="num">04</span></div>
  <p><strong>발췌(규칙 기반).</strong> 답변 원문을 마크다운에서 정리한 뒤, 동사가 있고 기호·링크가 없는 6~34단어 문장을 골라 2~4문장 연속 창을 만듭니다. 추천·비교 표현(best, but, however, depends, value 등)과 이름 언급, 숫자 밀도를 점수화해 대표 발췌를 고릅니다. 문장 자체는 손대지 않은 API 원문입니다.</p>
  <p><strong>난이도(A2·B1).</strong> 대표 발췌의 문장당 평균 단어 수 · 9글자 이상 긴 단어 비율 · 숫자 토큰 수로 정한 자체 표시입니다(공식 CEFR 판정 아님).</p>
  <p><strong>뜻풀이.</strong> 발췌에 등장한 표현만 미리 정리한 사전에서 최대 4개를 붙입니다.</p>
  <p><strong>발견 사실(discoveries.py).</strong> 30개 카테고리 순위 30×2개, 284편 발췌의 단어·문장·인용·엔티티 필드에서 5개 사실을 계산합니다. 모든 숫자는 <code>dataset.json</code>에서 나온 계산값입니다.</p>
  <p class="tiny">위 네 가지는 They said의 자체 계산이며, 출처: GenRank.com.</p>
</section>

<section class="rule-top">
  <div class="sec-head"><h2>읽을 때 주의</h2><span class="num">05</span></div>
  <div class="callout">
    <p>답변은 AI가 생성한 원문이며 틀렸거나 어색한 문장이 있을 수 있습니다. GenRank.com의 의견이나 품질·판매 순위가 아닙니다. 브랜드를 깎아내리려는 목적이 없으며, 순위는 “AI가 많이·먼저 언급한 정도”입니다.</p>
  </div>
  <p>미국판과 한국판은 서로 다른 지수입니다. 코다는 <strong>같은 카테고리</strong>의 미국판 2026-11-29 회차 순위와 한국판 2026-12-20 주간 순위를 나란히 보여 줄 뿐, 같은 질문의 한국어 답변을 대조한 것이 아닙니다.</p>
  <p>발췌는 GenRank.com 자료를 다시 판매하거나 지수 전체를 복제하려는 것이 아니라, 2~4문장 학습용 인용 + 원문 링크 구조입니다. GenRank.com 약관 §3에 따라 출처를 표기합니다.</p>
</section>

<section class="rule-top">
  <div class="sec-head"><h2>AI 도구 사용 범위 · 출처</h2><span class="num">06</span></div>
  <p><strong>AI 도구:</strong> 코드 작성·문장 정리·디자인 점검에 AI 도구의 도움을 받았습니다. 음성은 사용자의 브라우저에 내장된 영어 음성 합성(Web Speech API)을 그대로 쓰며, 사람 목소리를 복제하지 않습니다.</p>
  <p><strong>외부 데이터:</strong> 없음. 모든 문제·순위·발췌는 GenRank.com API v2 응답에서 나왔습니다.</p>
  <p><strong>출처: GenRank.com</strong> · 미국판 2026년 12월 에디션(2026-11-29 회차) · 한국판 2026-12-20 주간.</p>
  <p class="tiny">자료 수: 카테고리 {counts["categories"]} · 질문 {counts["questions"]} · 발췌 {counts["clips"]}. 자료 상태 안내 화면은 <a href="{r}offline/index.html">자료를 받지 못했을 때</a>에서 볼 수 있습니다.</p>
</section>
</main>
'''
    title = "소개와 자료 안내 — They said"
    desc = ("They said는 미국판 GenRank.com 2026년 12월 에디션(2026-11-29 회차)의 AI 답변 원문 발췌로 "
            "3분 영어 듣기를 하는 정적 학습 도구입니다. 쓰는 법, API 경로, 자체 계산 표시, 출처: GenRank.com.")
    jsonld = {"@context": "https://schema.org", "@type": "AboutPage", "name": "소개 — They said", "inLanguage": "ko"}
    doc = page_shell(
        title=title, desc=desc, path="about/index.html", depth=depth, section="about", meta=meta,
        body=body, og_img="/assets/og/home.png", extra_jsonld=jsonld, page_id="about",
    )
    (DIST / "about").mkdir(parents=True, exist_ok=True)
    (DIST / "about" / "index.html").write_text(doc, encoding="utf-8")


def build_offline(meta):
    depth = 1
    r = rel(depth)
    body = f'''<main id="main" class="wrap">
<p class="kicker">자료 상태 안내</p>
<h1>자료를 받지 못했을 때</h1>
<p class="lede">They said는 빌드 시점에 받아 둔 정적 자료로 만들어집니다. 새 회차를 받지 못하거나 자료가 비었을 때·응답이 느릴 때 화면에 나오는 안내입니다. 아래에서 [다시 시도]를 눌러 느린 응답 상태를 그대로 볼 수 있습니다.</p>

<section>
  <div class="sec-head"><h2>1. 새 회차 자료를 받지 못했을 때</h2><span class="num">API 오류 · 503</span></div>
  <div class="state-card state-error" id="state-demo">
    <span class="state-label">STATE · API_UNAVAILABLE (503)</span>
    <h3>새 회차 자료를 아직 받지 못했습니다</h3>
    <p>지금 보시는 화면은 마지막으로 받아 둔 <strong>2026년 12월 에디션(2026-11-29 회차)</strong> 자료입니다. 새 회차 데이터가 도착하면 이 안내가 사라집니다.</p>
    <p class="small" id="state-log" role="status" aria-live="polite">실패한 요청은 자동으로 세 번까지 다시 시도합니다.</p>
    <div class="btn-row"><button class="btn btn-red" id="state-retry" type="button">다시 시도</button><a class="btn btn-quiet" href="{r}w/2026-12/index.html">마지막 회차 안내 →</a></div>
  </div>
</section>

<section>
  <div class="sec-head"><h2>2. 검색·주제 결과가 비었을 때</h2><span class="num">빈 결과 · 필터 초기화</span></div>
  <div class="state-card state-empty">
    <span class="state-label">STATE · EMPTY_RESULT</span>
    <h3>이 조건에 맞는 문제가 없습니다</h3>
    <p>전체 60문제 검색에서 검색어·난이도(A2·B1)·복습함 필터를 함께 고르면 맞는 문제가 없을 수 있습니다. 실제 화면에는 아래 안내와 <strong>[필터 초기화]</strong> 버튼이 나타나고, 누르면 검색어와 필터가 모두 풀려 60문제로 돌아갑니다.</p>
    <div class="btn-row"><a class="btn btn-red" href="{r}library/index.html">전체 60문제에서 확인하기</a><a class="btn btn-quiet" href="{r}index.html">오늘의 3문제로 돌아가기 →</a></div>
  </div>
</section>

<section>
  <div class="sec-head"><h2>3. 응답이 느릴 때</h2><span class="num">느린 응답 · 지연 안내</span></div>
  <div class="state-card state-slow">
    <span class="state-label">STATE · SLOW_RESPONSE</span>
    <h3>평소보다 늦게 응답하고 있습니다</h3>
    <p><span class="spinner" aria-hidden="true"></span>자료를 확인하는 중… 잠시만 기다려 주세요. 페이지가 4초 안에 준비되지 않으면 모든 화면 상단에 같은 안내와 <strong>[다시 시도]</strong> 버튼이 자동으로 나타납니다. 음성 목록이 늦게 오면 [듣기] 버튼 아래에 “음성 목록을 불러오는 중”이 표시되고, 3초 안에 오디오가 시작되지 않으면 [스크립트 보기]로 풀 수 있다고 안내합니다.</p>
    <div class="btn-row"><a class="btn btn-quiet" href="{r}about/index.html">자료 안내 보기</a><a class="btn btn-quiet" href="{r}index.html">첫 화면으로</a></div>
  </div>
</section>

<section>
  <div class="sec-head"><h2>4. 음성 재생을 지원하지 않는 브라우저</h2><span class="num">TTS 없음 · 오류 · 지연</span></div>
  <div class="state-card">
    <span class="state-label">STATE · SPEECH_UNSUPPORTED</span>
    <h3>이 브라우저는 영어 음성 읽기를 지원하지 않습니다</h3>
    <p>문제 페이지의 대본과 정답은 자바스크립트 없이도 그대로 읽을 수 있습니다. 실제 화면에서는 [듣기]를 누를 때 음성 엔진이 없거나 차단·타임아웃되면 대본이 자동으로 다시 보이고 “스크립트를 읽어 보세요” 안내가 표시됩니다.</p>
    <div class="btn-row"><a class="btn" href="{r}library/index.html">문제 골라 보기 →</a></div>
  </div>
</section>

<section>
  <div class="sec-head"><h2>5. 오프라인·자료 로드 실패</h2><span class="num">오프라인 · DATA_LOAD_FAILED</span></div>
  <div class="state-card state-error">
    <span class="state-label">STATE · OFFLINE / DATA_LOAD_FAILED</span>
    <h3>오프라인 상태입니다 · 자료를 불러오지 못했습니다</h3>
    <p>They said는 각 페이지 HTML 안에 자료를 담은 정적 사이트입니다. <strong>정상 상태의 첫 HTML에는 오류 안내 문구를 넣지 않았습니다.</strong> 실제로 자료(JSON)를 읽지 못했을 때만 app.js가 오류 카드를 동적으로 만들고, 인터넷이 끊겼을 때는 오프라인 이벤트가 발생했을 때만 상단 배너를 만듭니다. 이미 열린 페이지는 계속 풀 수 있으며, 마지막으로 받아 둔 2026년 12월 에디션(2026-11-29 회차)으로 돌아갈 수 있습니다.</p>
    <div class="btn-row"><a class="btn btn-red" href="">다시 시도</a><a class="btn btn-quiet" href="{r}w/2026-12/index.html">마지막 회차 안내 →</a></div>
  </div>
</section>

<p class="tiny">위 상태 문구는 실제 화면(app.js·build.py)과 같습니다. 자료 출처: <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com 미국판(2026-11-29 회차)</a> · <a href="https://www.genrank.com/ko-kr" target="_blank" rel="noopener">한국판(2026-12-20 주간)</a></p>
</main>
'''
    title = "자료를 받지 못했을 때 — They said"
    desc = "They said의 API 오류(503), 빈 결과(필터 초기화), 느린 응답, 음성 미지원·지연, 오프라인·자료 로드 실패에서 보여 주는 안내 화면."
    doc = page_shell(title=title, desc=desc, path="offline/index.html", depth=depth, section="about", meta=meta,
                     body=body, og_img="/assets/og/home.png", page_id="states")
    (DIST / "offline").mkdir(parents=True, exist_ok=True)
    (DIST / "offline" / "index.html").write_text(doc, encoding="utf-8")


def build_404(meta):
    depth = 0
    r = rel(depth)
    body = f'''<main id="main" class="wrap">
<p class="kicker">404</p>
<h1>페이지를 찾지 못했습니다</h1>
<p class="lede">주소가 바뀌었거나 없는 문제입니다. 아래에서 다시 찾아가세요.</p>
<div class="btn-row"><a class="btn" href="./index.html">오늘의 3문제 →</a><a class="btn btn-quiet" href="./library/index.html">전체 60문제</a></div>
<p class="tiny" style="margin-top:16px">출처: <a href="https://www.genrank.com/en-us" target="_blank" rel="noopener">GenRank.com</a></p>
</main>
'''
    doc = page_shell(title="페이지를 찾지 못했습니다 — They said", desc="They said 404 페이지.", path="404.html",
                     depth=depth, section="", meta=meta, body=body, og_img="/assets/og/home.png", page_id="404")
    # GitHub Pages 의 404.html 은 없는 경로 그대로의 URL(예: /they-said/q/없는문제/)로 서빙되므로
    # 상대 링크(./)가 깨진다 → 404 쪽 링크·자원은 모두 사이트 절대 URL(SITE_URL 기준)로 바꾼다.
    doc = doc.replace('href="./', f'href="{SITE_URL}/').replace('src="./', f'src="{SITE_URL}/')
    doc = doc.replace('data-base="./"', f'data-base="{SITE_URL}/"')
    (DIST / "404.html").write_text(doc, encoding="utf-8")


def build_sitemap(meta, categories, questions):
    urls = [("", "1.0", "daily"), ("predict/", "0.7", "weekly"), ("library/", "0.8", "weekly"), ("w/2026-12/", "0.5", "weekly"),
            ("about/", "0.4", "monthly"), ("offline/", "0.2", "monthly")]
    urls += [(f"q/{q['slug']}/", "0.8", "weekly") for q in questions]
    urls += [(f"c/{c['key']}/", "0.7", "weekly") for c in categories]
    rows = []
    for path, pr, freq in urls:
        rows.append(
            f'  <url><loc>{e(canon(path))}</loc><lastmod>{BUILD_DATE}</lastmod>'
            f'<changefreq>{freq}</changefreq><priority>{pr}</priority></url>'
        )
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(rows) + "\n</urlset>\n")
    (DIST / "sitemap.xml").write_text(xml, encoding="utf-8")
    (DIST / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\n" f"Sitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8")


# ───────────────────────── og:image (Pillow) ─────────────────────────

NOTO_SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"
NOTO_SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
LIB_SERIF_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
LIB_SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"


def _wrap(draw, text, font, max_width):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=font) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def make_og(path, *, kicker, title, sub, footer="출처: GenRank.com · 2026년 12월 에디션 (2026-11-29 회차)"):
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1200, 630
    paper = (244, 239, 227)
    ink = (23, 21, 15)
    soft = (75, 70, 58)
    red = (178, 58, 42)
    img = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(img)
    # 괘선: 위 이중선, 아래 단선
    d.rectangle([60, 44, W - 60, 47], fill=ink)
    d.rectangle([60, 52, W - 60, 54], fill=ink)
    d.rectangle([60, H - 92, W - 60, H - 90], fill=ink)
    d.rectangle([60, 64, 66, 150], fill=red)

    f_brand = ImageFont.truetype(NOTO_SANS, 30)
    f_kick = ImageFont.truetype(NOTO_SANS, 26)
    f_title = None
    for fp in (LIB_SERIF_BOLD, NOTO_SERIF):
        try:
            f_title = ImageFont.truetype(fp, 60)
            break
        except Exception:
            continue
    f_title_ko = ImageFont.truetype(NOTO_SANS, 46)
    f_sub = ImageFont.truetype(NOTO_SANS, 28)
    f_foot = ImageFont.truetype(NOTO_SANS, 24)

    d.text((84, 72), "THEY SAID", font=f_brand, fill=ink)
    d.text((W - 60, 72), "미국 AI 답변 원문으로 3분 영어 듣기", font=f_kick, fill=soft, anchor="ra")
    d.text((84, 172), kicker, font=f_kick, fill=red)

    is_ko = bool(re.search(r"[가-힣]", title))
    tf = f_title_ko if is_ko else f_title
    lines = _wrap(d, title, tf, W - 170)[:4]
    y = 226
    lh = 70 if not is_ko else 60
    for ln in lines:
        d.text((84, y), ln, font=tf, fill=ink)
        y += lh

    # 아래 설명
    sy = max(y + 18, 430)
    for ln in _wrap(d, sub, f_sub, W - 170)[:2]:
        d.text((84, sy), ln, font=f_sub, fill=soft)
        sy += 38

    d.text((84, H - 70), relabel(footer), font=f_foot, fill=soft)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG", optimize=True)


def build_og(meta, categories, questions):
    ogdir = DIST / "assets" / "og"
    if ogdir.exists():
        shutil.rmtree(ogdir)
    ogdir.mkdir(parents=True, exist_ok=True)
    make_og(ogdir / "home.png", kicker="아침 지하철 8시 · 3분 영어 듣기",
            title="미국 AI가 진짜 쓴 영어 문장으로, 3분 듣기",
            sub="미국판 GenRank.com 2026년 12월 에디션 · 60문제 · 매일 다른 3문제 · 빈칸 채우기와 한국판 1위 코다")
    make_og(ogdir / "predict.png", kicker="30초 예측 게임 · 미국 AI vs 한국 AI",
            title="누가 1위라 말했을까?",
            sub="미국판 2026-11-29 회차 · 한국판 2026-12-20 주간 · 3개 주제 6번 예측 · 출처: GenRank.com")
    for q in questions:
        f = q["clips"][q["featured"]]
        make_og(ogdir / f"q-{q['slug']}.png",
                kicker=f"QUESTION {q['id']:02d}/60 · {q['category_name_ko']} · {q['level']} · {fmt_sec(f['seconds'])}",
                title=q["text"], sub="미국 AI 6곳의 답변 원문 발췌를 듣고 빈칸에 들어갈 이름 고르기")
    for c in categories:
        top = c["rankings_en"][0]["name"]
        make_og(ogdir / f"c-{c['key']}.png",
                kicker="카테고리 · 미국판 2026-11-29 회차",
                title=f'{c["name_en"]} · {c["name_ko"]}',
                sub=f"미국판 1위 {top} · 질문 {len(c['questions'])}개 · 한국판 2026-12-20 주간 비교")


# ───────────────────────── main ─────────────────────────

def main():
    ds = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    meta, categories, questions = ds["meta"], ds["categories"], ds["questions"]
    install_relabel(meta)
    qs_by_slug = {q["slug"]: q for q in questions}
    cat_by_key = {c["key"]: c for c in categories}

    # 정답 줄/빈칸 위치 계산 (build 단계에서 한 번)
    for q in questions:
        f = q["clips"][q["featured"]]
        ans = q["quiz"]["answer"]
        q["_answer_line"] = find_answer_line(f["sentences"], ans)

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    shutil.copytree(ASSETS, DIST / "assets", ignore=shutil.ignore_patterns("*.md"))
    (DIST / "assets" / "og").mkdir(parents=True, exist_ok=True)

    # 빌드 날짜 기준 오늘의 3문제 (홈 정적 렌더)
    index_items = [
        {"id": q["id"], "slug": q["slug"], "text": q["text"], "cat_en": q["category_name_en"],
         "cat_ko": q["category_name_ko"], "theme": q["theme"], "level": q["level"],
         "seconds": q["clips"][q["featured"]]["seconds"], "url": f"q/{q['slug']}/index.html"}
        for q in questions
    ]
    today = pick_today(index_items, BUILD_DATE, "all", "all", 0)
    today_slugs = [t["slug"] for t in today]

    discoveries = compute_discoveries(ds)
    weekly = None
    if WEEKLY_UPDATE_FILE.exists():
        try:
            weekly = json.loads(WEEKLY_UPDATE_FILE.read_text(encoding="utf-8"))
        except Exception as ex:
            print("weekly-update.json 읽기 실패:", ex, file=sys.stderr)
    build_home(meta, categories, questions, qs_by_slug, index_items, today_slugs, discoveries=discoveries, weekly=weekly)
    build_predict(meta, categories, questions)
    build_library(meta, categories, questions)
    build_edition(meta, categories, questions, weekly=weekly)
    build_about(meta, questions, discoveries=discoveries, weekly=weekly)
    build_offline(meta)
    build_404(meta)

    # 주제 순서대로 문제를 이어 이전/다음 링크
    ordered = [qs_by_slug[s] for c in categories for s in c["questions"]]
    for i, q in enumerate(ordered):
        prev_q = ordered[i - 1] if i > 0 else None
        next_q = ordered[i + 1] if i + 1 < len(ordered) else None
        sibs = [s for s in cat_by_key[q["category"]]["questions"] if s != q["slug"]]
        sibling_q = qs_by_slug[sibs[0]] if sibs else None
        build_question(meta, cat_by_key[q["category"]], q, i + 1, len(ordered), prev_q, next_q, sibling_q=sibling_q, first_q=ordered[0])
    for c in categories:
        build_category(meta, c, qs_by_slug, weekly=weekly)
    build_sitemap(meta, categories, questions)

    if not NO_OG:
        build_og(meta, categories, questions)
    else:
        (DIST / "assets" / "og").mkdir(parents=True, exist_ok=True)
        # no-og fallback placeholder note
        (DIST / "assets" / "og" / "README.txt").write_text("og images skipped (--no-og)", encoding="utf-8")

    # dist 외부로 공개하지 않을 내부 자료(자체 점수)는 넣지 않는다. data 공개 사본:
    pub = {
        "meta": meta, "categories": categories,
        "questions": [{k: v for k, v in q.items() if not k.startswith("_")} for q in questions],
    }
    (DIST / "data").mkdir(exist_ok=True)
    (DIST / "data" / "they-said.json").write_text(json.dumps(pub, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    n_pages = sum(1 for _ in DIST.rglob("*.html"))
    print(f"built {n_pages} html pages · today(build {BUILD_DATE}) = {today_slugs} · SITE_URL={SITE_URL}")


if __name__ == "__main__":
    main()
