#!/usr/bin/env python3
"""They said — 원본 API JSON → 학습 데이터셋(발췌 클립·퀴즈·코다) 파생 스크립트.

입력:  downloads/genrank-2027/data/they-said/   (fetch_genrank.py 가 캐시한 원본 응답)
출력:  work/they-said-app/data/they-said/dataset.json 외
        - 클립은 규칙 기반으로 AI 답 원문(response_text)에서 2~4문장을 그대로 발췌한다.
        - 문장은 사람이 손대지 않고 API 원문 그대로 보존한다.
        - 각 클립에는 GenRank.com 질문 페이지 링크와 측정 주(2026-11-29 / 2026-12-20)를 붙인다.
"""
import json
import os
import re
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote

APP = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[3]


def _resolve_raw() -> Path:
    """원본 API 캐시 위치. 로컬 작업공간은 downloads/genrank-2027/data/they-said,
    GitHub Actions 체크아웃(저장소 루트)은 .cache/genrank/they-said. GENRANK_CACHE_DIR 로 덮어쓴다."""
    env = os.environ.get("GENRANK_CACHE_DIR")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    ws = here.parents[3] if len(here.parents) > 3 else None
    if ws and (ws / "downloads" / "genrank-2027").exists():
        return ws / "downloads" / "genrank-2027" / "data" / "they-said"
    return APP / ".cache" / "genrank" / "they-said"


RAW = _resolve_raw()
OUT = APP / "data" / "they-said"

# 회차: 캐시의 weeks.json(fetch_genrank.py weeks 가 기록 · 자동 갱신) → 없으면 현재 에디션 기본값
_WK = json.loads((RAW / "weeks.json").read_text(encoding="utf-8")) if (RAW / "weeks.json").exists() else {}
EN_WEEK = _WK.get("en_week") or "2026-11-29"
KO_WEEK = _WK.get("ko_week") or "2026-12-20"
EN_WEEK_LABEL = _WK.get("en_week_label") or "2026-11-29 회차 · 12월 월간 에디션"
KO_WEEK_LABEL = _WK.get("ko_week_label") or "2026-12-20 주간"
_ED_DATE = date.fromisoformat(EN_WEEK) + timedelta(days=2)
EN_EDITION_TAG = f"{_ED_DATE.month}월 월간 에디션"
EDITION = f"{_ED_DATE.year}년 {_ED_DATE.month}월 에디션"

THEMES = {
    "products-food-instant": "food",
    "products-food-coffee": "food",
    "products-food-breakfast": "food",
    "products-food-snacks": "food",
    "products-food-tea": "food",
    "products-food-softdrinks": "food",
    "products-food-dairy": "food",
    "products-home-appliances-small": "home",
    "products-home-vacuums": "home",
    "products-home-coffee-machines": "home",
    "products-electronics-computers": "tech",
    "products-electronics-peripherals": "tech",
    "products-electronics-audio": "tech",
    "products-electronics-phones": "tech",
    "products-electronics-wearables": "tech",
    "products-electronics-smarthome": "tech",
    "products-beauty-skincare": "beauty",
    "products-beauty-suncare": "beauty",
    "products-health-sleep": "beauty",
    "services-travel-airlines": "travel",
    "places-accommodations": "travel",
    "places-travel-countries": "travel",
    "services-travel-booking": "travel",
    "software-lifestyle-translation": "apps",
    "software-education-languages": "apps",
    "software-entertainment-videostreaming": "apps",
    "software-health-fitness": "life",
    "services-fitness-gyms": "life",
    "content-books-selfhelp": "life",
    "products-sports-running": "life",
}

THEME_INFO = [
    {"id": "food", "name_ko": "음식·음료"},
    {"id": "home", "name_ko": "집·주방"},
    {"id": "tech", "name_ko": "테크·가전"},
    {"id": "beauty", "name_ko": "뷰티·건강"},
    {"id": "travel", "name_ko": "여행·숙소"},
    {"id": "apps", "name_ko": "앱·서비스"},
    {"id": "life", "name_ko": "운동·습관"},
]

# ───────────────────────── 문장 클리닝 ─────────────────────────

EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D\u2190-\u21FF\u2B00-\u2BFF\u2300-\u23FF]"
)
SOURCES = [
    "The Takeout", "The Kitchn", "NYT Wirecutter", "Wirecutter", "Eater", "Sporked",
    "Serious Eats", "Food & Wine", "Bon Appétit", "Bon Appetit", "CNET", "Forbes",
    "Healthline", "Tom's Guide", "Tom’s Guide", "TechRadar", "Consumer Reports",
    "Good Housekeeping", "Epicurious", "Taste of Home", "Southern Living",
    "The Spruce Eats", "USA Today", "BBC", "CNN", "Reddit", "The New York Times",
    "The Verge", "Engadget", "Wired", "Runner's World", "Runner’s World", "Outside",
    "Car and Driver", "Road & Track", "ZDNET", "PCMag", "The Strategist", "BGR",
]
SOURCE_TAIL_RE = re.compile(
    r"\s+(?:" + "|".join(re.escape(s) for s in SOURCES) + r")\s*\."
)
ABBREV = ["U.S.", "U.K.", "U.S.A.", "e.g.", "i.e.", "etc.", "vs.", "Dr.", "Mr.", "Ms.",
          "Mrs.", "No.", "St.", "approx.", "Inc.", "Co.", "Jr.", "Sr.", "a.m.", "p.m.",
          "Ph.D.", "Jan.", "Feb.", "Aug.", "Sep.", "Sept.", "Oct.", "Nov.", "Dec."]
DROP_LABELS = [
    "The Vibe", "Why it's great", "Why it’s great", "Why it works", "Approx. Price",
    "Approx. price", "Price", "Pros", "Cons", "Key Features", "Key features",
    "Key Specs", "Key specs", "Specs", "Specifications", "Features", "Type", "Size",
    "Weight", "Material", "Dimensions", "Colors", "Color", "Warranty", "Best for",
]


def clean_response(text: str):
    """응답 원문 → 정제 문장 리스트(문단 순서 유지)."""
    t = text.replace("\r", "")
    # 마크다운 링크 [label](url) → label
    t = re.sub(r"\[([^\]\n]+)\]\((?:https?://|www\.)[^)\s]+\)", r"\1", t)
    t = re.sub(r"https?://\S+", " ", t)
    t = t.replace("Go to product viewer dialog for this item.", " ")
    t = re.sub(r"\\\(([^)]*)\\\)", r"\1", t)
    t = re.sub(r"\\([()\[\]~\-_#%&*:])", r"\1", t)
    t = re.sub(r"\[\d{1,2}\]", " ", t)
    t = EMOJI_RE.sub(" ", t)
    t = re.sub(r"[\u200B-\u200F\u202A-\u202E]", "", t)

    sentences = []
    for raw_line in t.split("\n"):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("|"):
            continue  # 마크다운 표는 발췌 대상에서 제외
        if re.match(r"^[-*_]{3,}$", line):
            continue
        heading = re.match(r"^#{1,6}\s*(.*)$", line)
        if heading:
            line = heading.group(1).strip()
            line = re.sub(r"\*\*|__", "", line).strip()
            # 제목은 문장으로 쓰지 않는다(서술어가 없는 조각이 대부분)
            continue
        # 불릿/번호 제거
        line = re.sub(r"^\s*(?:[-*•▪◦]|\d{1,2}[.)])\s+", "", line)
        line = line.replace("**", "").replace("__", "")
        # 이탤릭 *단어* → 단어 (불릿 제거 후 남은 별표)
        line = re.sub(r"(?<!\*)\*([^*\n]{1,60})\*(?!\*)", r"\1", line)
        line = line.replace(">", " ")
        # 라벨 조각 정리
        m = re.match(r"^([A-Z][A-Za-z'’ ]{1,24}|Approx\. price)\s*:\s*(.*)$", line)
        if m:
            label, rest = m.group(1).strip(), m.group(2).strip()
            if label in DROP_LABELS:
                if label in ("Why it's great", "Why it’s great", "Why it works") and rest:
                    line = rest
                else:
                    continue
            elif label.lower().startswith("best for") or label in ("Best overall", "Runner-Up", "Runner-up", "Top pick", "Best"):
                # "Best overall: MAMA ... — savory..." → 라벨을 문장 안에 자연스럽게 유지
                line = f"{label}: {rest}" if rest else line
        # 출처 이름 뒤 공백+마침표 제거 (예: "sour cream The Takeout .")
        line = SOURCE_TAIL_RE.sub(".", line)
        # Copilot 답 끝에 붙는 인용 번호(예: "ratings 1. Consumer", "pick 1.") 제거
        line = re.sub(r"(?<=[a-z0-9%)\]”’])\s+\d{1,2}\s*\.(?=\s+[A-Z\"“]|$)", ".", line)
        line = re.sub(r"\s+([.,!?;:])", r"\1", line)
        line = re.sub(r"\s{2,}", " ", line).strip()
        if not line:
            continue
        for s in split_sentences(line):
            s = s.strip()
            if s:
                sentences.append(s)
    return sentences


def split_sentences(line: str):
    out = []
    buf = ""
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        buf += ch
        if ch in ".!?":
            # 소수/약어/이모티콘 보호
            if ch == "." and i + 1 < n and line[i + 1].isdigit():
                i += 1
                continue
            tail = buf
            if any(tail.endswith(a) for a in ABBREV):
                i += 1
                continue
            # 다음 글자가 공백이거나 끝일 때만 문장 경계
            j = i + 1
            while j < n and line[j] in "\"')”’ ]":
                j += 1
            if j >= n or line[j] == " " or line[j] == "\t":
                if ch == "." and re.search(r"\b[A-Z]$", buf[:-1]) and i + 1 < n and line[i + 1] == " " and line[i + 2:i + 3].isupper() and len(buf) <= 4:
                    # 이니셜("J. K.") 보호
                    i += 1
                    continue
                out.append(buf.strip())
                buf = ""
                # 공백 건너뛰기
                while j < n and line[j] in " ":
                    j += 1
                i = j
                continue
        i += 1
    if buf.strip():
        out.append(buf.strip())
    return out


VERB_HINTS = set("""
is are was were be been being am has have had do does did can could will would should may might must
's 're 've 'll 'd isn't aren't wasn't weren't doesn't don't didn't won't can't couldn't shouldn't wouldn't
to offer offers offered provide provides provided deliver delivers delivered rank ranks ranked win wins won
keep keeps kept add adds added help helps helped work works worked give gives gave get gets got cost costs
take takes took need needs needed include includes included feature features featured mean means meant
show shows showed let lets bring brings stand stands remain remains depend depends make makes made
use uses used come comes came go goes went look looks looked feel feels felt seem seems seemed
recommend recommends recommended prefer prefers preferred choose choose chose pick picks picked
""".split())
REC_WORDS = [
    "best", "top", "recommend", "worth", "value", "budget", "affordable", "cheaper", "cheap",
    "price", "popular", "favorite", "favourite", "classic", "reliable", "trusted", "quality",
    "standout", "solid", "great", "excellent", "ideal", "perfect", "good for", "works well",
    "depends", "however", "but", "while", "though", "although", "compared", "rather", "option",
    "choice", "pick", "go-to", "staple", "splurge", "deal", "bang for your buck", "gold standard",
    "versatile", "easy to", "simple", "convenient", "winner", "runner-up", "all-around",
    "everyday", "beginner", "beginner-friendly", "for most", "if you", "instead",
]
CONTRAST_WORDS = ["but ", "however", "though", "although", "while ", "whereas", "instead",
                  "on the other hand", "depends", "if you", "unless", "rather than", "compared"]
BAD_PATTERNS = [
    re.compile(r"http", re.I), re.compile(r"www\."), re.compile(r"[\[\]{}|\\*#<>]"),
    re.compile(r"\bclick\b", re.I), re.compile(r"\bimage\b", re.I), re.compile(r"\bviewer\b", re.I),
    re.compile(r"\bsee (?:the )?(?:chart|table|graph|image)\b", re.I),
    re.compile(r"as an ai\b", re.I), re.compile(r"i (?:don't|do not|cannot|can't) (?:have|access|browse)", re.I),
    re.compile(r"(?:^|\s)(?:Go to|Click|Tap|Scroll)(?:\s|$)"),
]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).replace("’", "'").replace("‘", "'")
    s = s.replace("“", '"').replace("”", '"').replace("—", "-").replace("–", "-")
    return s.lower()


def sentence_stats(s: str):
    words = re.findall(r"[A-Za-z0-9$%¢'’\-]+", s)
    alpha_chars = sum(1 for c in s if c.isalpha())
    return words, alpha_chars


def valid_sentence(s: str):
    if len(s) < 14 or len(s) > 240:
        return False
    if not s[0].isalnum() and s[0] not in "\"'“‘":
        return False
    if s[-1] not in ".!?":
        return False
    for pat in BAD_PATTERNS:
        if pat.search(s):
            return False
    words, alpha = sentence_stats(s)
    if len(words) < 6 or len(words) > 34:
        return False
    if alpha / max(1, len(s.replace(" ", ""))) < 0.72:
        return False
    # 한글이 섞인 문장(목록 밖)은 제외
    if re.search(r"[가-힣]", s):
        return False
    # 볼드 잔여물/과도한 기호
    if s.count('"') > 4 or s.count("(") != s.count(")") or s.count(":") > 1:
        return False
    return True


def has_verb(s: str):
    low = norm(s)
    toks = re.findall(r"[a-z']+", low)
    return any(t in VERB_HINTS for t in toks)


def display_name(name: str) -> str:
    """퀴즈 보기용 표시 이름: 괄호 수식어 제거."""
    n = re.sub(r"\s*\([^)]*\)", "", name)
    n = re.sub(r"\s+/\s+.*$", "", n)
    n = re.sub(r"\s+", " ", n).strip(" -—")
    return n or name


STOP_TOK = {"the", "for", "and", "with", "plus", "new", "of", "in", "on", "by", "to", "a", "an"}


def _has_digit(t):
    return any(c.isdigit() for c in t)


def _num_conflict(ns: str, pos: int, digits):
    """매칭 위치 뒤에 엔티티 숫자와 다른 숫자가 붙어 있으면 다른 제품으로 본다."""
    if pos < 0:
        return False
    tail = ns[pos:pos + 110]
    m = re.search(r"\b(\d+[a-z]?)\b", tail)
    if not m:
        return False
    return m.group(1) not in digits


def entity_in_sentence(s: str, name: str):
    """엔티티 이름이 문장에 실제로 나오는지(중간 강도 매칭).
    'Google Pixel 10a' 가 'Google Pixel 10 Pro' 에 걸리는 오매칭은 숫자 충돌 검사로 막고,
    'Apple AirPods Pro 3' ↔ 'Apple AirPods Pro' 처럼 숫자 꼬리만 빠진 표기는 허용한다."""
    ns = norm(s)
    nn = norm(display_name(name))
    nn = re.sub(r"\s+", " ", nn).strip()
    if not nn:
        return False
    m = re.search(r"(?<![a-z0-9])" + re.escape(nn) + r"(?![a-z0-9])", ns)
    if m:
        return True
    # 붙여 쓴 형태("La Croix" ↔ "LaCroix")
    joined = nn.replace(" ", "")
    if len(joined) >= 6 and joined in ns.replace(" ", ""):
        return True
    toks = [t for t in re.split(r"[^a-z0-9]+", nn) if t and t not in STOP_TOK and len(t) >= 2]
    if not toks:
        return False
    core = [t for t in toks if not _has_digit(t)]
    digits = [t for t in toks if _has_digit(t)]

    def wb(t):
        return re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", ns)

    if core and all(wb(t) for t in core) and all(wb(d) for d in digits):
        last_pos = max(ns.rfind(t) for t in core)
        if not _num_conflict(ns, last_pos, digits):
            return True
    # 앞 2개 핵심 토큰이 붙어 나오면 인정 ("Amazon Echo Dot Max" ↔ "Amazon Echo")
    if len(core) >= 2:
        pref = core[0] + " " + core[1]
        pm = re.search(r"(?<![a-z0-9])" + re.escape(pref) + r"(?![a-z0-9])", ns)
        if pm and not _num_conflict(ns, pm.start(), digits):
            return True
    if len(core) == 1 and len(core[0]) >= 4 and wb(core[0]) and all(wb(d) for d in digits) and not _num_conflict(ns, ns.rfind(core[0]), digits):
        return True
    return False


def sentence_score(s: str, entity_names):
    low = norm(s)
    words, _ = sentence_stats(s)
    score = 0.0
    rec = sum(1 for w in REC_WORDS if w in low)
    score += min(rec, 4) * 1.2
    if any(w in low for w in CONTRAST_WORDS):
        score += 1.6
    if any(entity_in_sentence(s, n) for n in entity_names):
        score += 2.2
    # 숫자가 많으면 듣기 부담 ↑
    digits = sum(1 for w in words if any(c.isdigit() for c in w))
    score -= max(0, digits - 1) * 0.9
    # 너무 길거나 짧은 문장 감점
    wc = len(words)
    if wc < 8:
        score -= 1.0
    if wc > 26:
        score -= 1.5
    # 딱딱한 상투구 감점
    if re.search(r"\b(overall|in summary|in conclusion|it's important to note|keep in mind that|note that)\b", low):
        score -= 1.0
    if low.startswith(("assuming", "when evaluating", "when it comes to", "based on", "here ")):
        score -= 0.4
    return score


def extract_clip(cleaned, response_entities, require_entity=True, top_n=3):
    """정제 문장에서 2~4문장 연속 창을 골라 클립을 만든다.
    require_entity=False 면 엔티티가 없는 창도 허용(표 위주 답의 산문 폴백)."""
    # 유효 문장만 남기되 원래 순서를 유지
    sents = [s for s in cleaned if valid_sentence(s)]
    if not sents:
        return None
    ent_names = [e["name"] for e in response_entities]
    top_ent = response_entities[0] if response_entities else None

    best = None
    n = len(sents)
    for i in range(n):
        for j in range(i + 1, min(i + 4, n) + 1):  # 2~4문장
            window = sents[i:j]
            if len(window) < 2:
                continue
            wc = sum(len(sentence_stats(w)[0]) for w in window)
            if wc < (28 if require_entity else 24) or wc > (74 if require_entity else 70):
                continue
            # 창 안에 동사 있는 문장이 절반 이상(폴백은 전부)
            verb_ok = sum(1 for w in window if has_verb(w))
            if require_entity:
                if verb_ok < max(1, len(window) - 1):
                    continue
            elif verb_ok < len(window):
                continue
            # 창 안에 엔티티가 하나 이상
            mentioned = [e for e in response_entities if any(entity_in_sentence(w, e["name"]) for w in window)]
            if require_entity and not mentioned:
                continue
            has_top = top_ent is not None and any(entity_in_sentence(w, top_ent["name"]) for w in window)
            sscore = sum(sentence_score(w, ent_names) for w in window) / len(window)
            contrast_n = sum(1 for w in window if any(c in norm(w) for c in CONTRAST_WORDS))
            rec_n = sum(1 for w in window if any(r in norm(w) for r in REC_WORDS))
            digits = sum(1 for w in window for t in sentence_stats(w)[0] if any(c.isdigit() for c in t))
            score = sscore * 2 + contrast_n * 1.1 + min(rec_n, 4) * 0.5
            if has_top:
                score += 2.5  # 퀴즈 정답(1번 이름)이 클립에 들어 있어야 귀가 답을 들을 수 있다
            # 창이 문장 2개면 살짝 불리, 3~4개 선호
            if len(window) == 2:
                score -= 0.3
            # 문단이 바뀌는지(원문에서 떨어진 문장끼리)는 알 수 없음 — 대신 앞쪽 문장 선호
            score -= i * 0.06
            score -= max(0, digits - 4) * 0.5

            # 창 안 엔티티 순위(가장 먼저 나온 = rank 최소)
            mentioned_sorted = sorted(mentioned, key=lambda e: e.get("rank", 99))
            answer_ent = mentioned_sorted[0] if mentioned_sorted else None
            cand = {
                "sentences": window,
                "words": wc,
                "seconds": max(3, round(wc / 2.55)),
                "answer_entity": ({"name": answer_ent["name"], "slug": answer_ent.get("slug", "")} if answer_ent else None),
                "mentioned": [{"name": e["name"], "slug": e.get("slug", ""), "rank": e.get("rank")} for e in mentioned_sorted[:4]],
                "has_top_entity": has_top,
                "has_entity": bool(mentioned),
                "score": round(score, 2),
            }
            if best is None or cand["score"] > best["score"]:
                best = cand
    return best


def question_level(clip_sentences):
    words = [t for s in clip_sentences for t in sentence_stats(s)[0]]
    n = max(1, len(words))
    wps = n / max(1, len(clip_sentences))
    long_ratio = sum(1 for w in words if len(re.sub(r"[^A-Za-z]", "", w)) >= 9) / n
    digits = sum(1 for w in words if any(c.isdigit() for c in w))
    hard = 0
    if wps > 14.5:
        hard += 1
    if long_ratio > 0.16:
        hard += 1
    if digits > 3:
        hard += 1
    return "B1" if hard >= 2 else "A2"


# 어휘/표현 뜻풀이 사전 (규칙 기반 매칭 — 클립에 나온 표현만 최대 4개 표시)
GLOSSARY = [
    ("gold standard", "모범·기준으로 삼는 것"),
    ("bang for your buck", "값어치를 톡톡히 하는"),
    ("value for money", "가격 대비 값어치"),
    ("worth it", "살 만한 가치가 있는"),
    ("worth buying", "살 만한"),
    ("budget-friendly", "가격 부담이 적은"),
    ("affordable", "가격이 알맞은"),
    ("splurge", "과시성 지출·비싼 쪽"),
    ("go-to", "믿고 찾는 것"),
    ("standout", "눈에 띄게 뛰어난 것"),
    ("all-around", "두루 좋은"),
    ("no-brainer", "고민 없이 고를 만한 것"),
    ("runner-up", "2위·아쉬운 차석"),
    ("top pick", "가장 먼저 고르는 것"),
    ("staple", "늘 쓰는 기본템"),
    ("reliable", "믿을 만한"),
    ("durable", "오래 쓰는"),
    ("versatile", "여러 용도로 쓰는"),
    ("easy to", "하기 쉬운"),
    ("worth the price", "값을 하는"),
    ("best overall", "전체 1위"),
    ("best for", "~에 가장 알맞은"),
    ("if you", "~라면"),
    ("however", "하지만"),
    ("instead", "대신에"),
    ("though", "그렇지만"),
    ("while", "~인 반면"),
    ("compared", "비교하면"),
    ("depends", "~에 따라 다르다"),
    ("popular", "인기 있는"),
    ("classic", "고전적·대표적인"),
    ("favorite", "가장 좋아하는"),
    ("taste test", "맛 평가·시식 테스트"),
    ("per serving", "1인분당"),
    ("per pack", "1봉당"),
    ("subscription", "정기 구독"),
    ("beginner", "초보자"),
    ("everyday", "매일 쓰는"),
    ("comfort", "편안함·익숙함"),
    ("premium", "고급의"),
    ("quality", "품질"),
    ("solid", "믿을 만한·탄탄한"),
    ("great value", "값어치가 큰"),
    ("good value", "값어치가 좋은"),
    ("lower cost", "더 낮은 비용"),
    ("save", "아끼다"),
    ("deal", "할인·거래"),
    ("recommend", "추천하다"),
    ("picky", "까다로운"),
    ("sensitive skin", "민감성 피부"),
    ("sensitive", "민감한"),
    ("noise-cancelling", "소음 차단"),
    ("battery life", "배터리 지속 시간"),
    ("long-haul", "장거리"),
    ("all-inclusive", "일체 포함 요금제"),
    ("budget", "저가의·예산"),
    ("light sleeper", "잠이 얕은 사람"),
    ("winding down", "하루를 마무리하며 긴장을 푸는"),
    ("relaxation", "긴장 완화·휴식"),
    ("habit", "습관"),
    ("beginner-friendly", "초보자에게 맞는"),
    ("in the long run", "길게 보면"),
    ("up front", "앞서·미리"),
    ("trial", "체험·시험"),
    ("free tier", "무료 요금제"),
    ("ad-free", "광고 없는"),
    ("trade-off", "맞바꿈·트레이드오프"),
    ("sturdy", "튼튼한"),
    ("lightweight", "가벼운"),
    ("customer service", "고객 응대"),
]


def glossary_for(sentences):
    text = " ".join(sentences).lower()
    found = []
    for term, meaning in GLOSSARY:
        if term in text:
            found.append({"term": term, "meaning": meaning})
        if len(found) >= 4:
            break
    return found


# ───────────────────────── 조립 ─────────────────────────

def _week_file(lang: str, kind: str, name: str, week: str, week_agnostic: bool = False) -> Path:
    """v4 회차별 캐시(RAW/weeks/{week}/{lang}/{kind}/)를 먼저 읽고,
    없으면 v3 평면 캐시(RAW/{lang}/{kind}/)를 같은 회차일 때만 사용한다."""
    p = RAW / "weeks" / week / lang / kind / name
    if p.exists():
        return p
    leg = RAW / lang / kind / name
    if not leg.exists():
        raise FileNotFoundError(f"cache missing: {p} (legacy {leg} 없음)")
    d = json.loads(leg.read_text(encoding="utf-8"))
    if week_agnostic and kind == "questions":
        return leg
    fw = d.get("week_start") or ((d.get("meta") or {}).get("week_start") if isinstance(d.get("meta"), dict) else None)
    if kind == "qresults":
        wks = {r.get("week_start") for r in (d.get("results") or []) if r.get("week_start")}
        if wks == {week}:
            return leg
    elif fw == week:
        return leg
    got = fw
    if kind == "qresults":
        got = sorted(wks)
    raise FileNotFoundError(f"cache week mismatch: 요청 {week}, {leg} 의 회차 {got}")


def load_inputs():
    cats = json.loads((RAW / "categories.json").read_text(encoding="utf-8"))
    sel = json.loads((RAW / "selection.json").read_text(encoding="utf-8"))
    weeks = []
    batch_dir = RAW / "weeks" / EN_WEEK / "en" / "qresults"
    if batch_dir.exists():
        weeks = sorted(batch_dir.glob("batch-*.json"))
    if not weeks:
        weeks = sorted(_week_file("en", "qresults", "batch-1.json", EN_WEEK).parent.glob("batch-*.json"))
    results = []
    for b in weeks:
        payload = json.loads(b.read_text(encoding="utf-8"))
        bad = [r.get("question", {}).get("slug") for r in payload.get("results", [])
               if r.get("week_start") and r.get("week_start") != EN_WEEK]
        if bad:
            raise SystemExit(f"qresults week mismatch: {b} has {bad[:3]} not {EN_WEEK}. fetch_genrank.py phase2 를 새 회차로 다시 실행하세요.")
        results.extend(payload["results"])
    runs_en_p = RAW.parent / "runs_en.json"
    runs_ko_p = RAW.parent / "runs_ko.json"
    runs_en = json.loads((runs_en_p if runs_en_p.exists() else RAW / "runs_en.json").read_text(encoding="utf-8"))["runs"]
    runs_ko = json.loads((runs_ko_p if runs_ko_p.exists() else RAW / "runs_ko.json").read_text(encoding="utf-8"))["runs"]
    return cats, sel, results, runs_en, runs_ko


def main():
    cats_raw, sel, results, runs_en, runs_ko = load_inputs()
    res_by_slug = {r["question"]["slug"]: r for r in results}
    assert len(res_by_slug) == len(sel["questions"]), (len(res_by_slug), len(sel["questions"]))

    categories_out = []
    cat_by_key = {}
    for c in cats_raw["categories"]:
        key = c["key"]
        en_rk = json.loads(_week_file("en", "rankings", f"{key}.json", EN_WEEK).read_text(encoding="utf-8"))
        ko_rk = json.loads(_week_file("ko", "rankings", f"{key}.json", KO_WEEK).read_text(encoding="utf-8"))
        if en_rk.get("week_start") and en_rk["week_start"] != EN_WEEK:
            raise SystemExit(f"en rankings week mismatch: {key} {en_rk['week_start']} != {EN_WEEK}")
        if ko_rk.get("week_start") and ko_rk["week_start"] != KO_WEEK:
            raise SystemExit(f"ko rankings week mismatch: {key} {ko_rk['week_start']} != {KO_WEEK}")
        en_list = [{
            "rank": x["rank"], "slug": x["slug"], "name": x["name"], "score": x["score"],
            "url": f"https://www.genrank.com/en-us/e/{quote(x['slug'])}",
        } for x in en_rk["rankings"]]
        ko_list = [{
            "rank": x["rank"], "slug": x["slug"], "name": x["name"], "score": x["score"],
            "url": f"https://www.genrank.com/ko-kr/e/{quote(x['slug'])}",
        } for x in ko_rk["rankings"]]
        entry = {
            "key": key,
            "name_en": c["name_en"],
            "name_ko": c["name_ko"],
            "theme": THEMES[key],
            "url_en": f"https://www.genrank.com/en-us/c/{key}",
            "url_ko": f"https://www.genrank.com/ko-kr/c/{key}",
            "week_en": en_rk.get("week_start", EN_WEEK),
            "week_ko": ko_rk.get("week_start", KO_WEEK),
            "methodology_en": en_rk.get("methodology_version"),
            "methodology_ko": ko_rk.get("methodology_version"),
            "rankings_en": en_list,
            "rankings_ko": ko_list,
            "questions": [],
        }
        categories_out.append(entry)
        cat_by_key[key] = entry

    questions_out = []
    report_rows = []
    for idx, item in enumerate(sel["questions"]):
        slug = item["slug"]
        ckey = item["category"]
        r = res_by_slug[slug]
        q = r["question"]
        cat = cat_by_key[ckey]
        models_meta = {m["model_id"]: m for m in r["models"]}
        clips = []
        for resp in r["responses"]:
            mid = resp["model_id"]
            m = models_meta.get(mid, {"name": mid, "provider": "", "weight": 0})
            if resp.get("status") != "ok" or not resp.get("response_text"):
                continue
            cleaned = clean_response(resp["response_text"])
            ents = resp.get("entities") or []
            clip = extract_clip(cleaned, ents, require_entity=True)
            if not clip:
                clip = extract_clip(cleaned, ents, require_entity=False)
            if not clip:
                continue
            top_ent = ents[0] if ents else None
            clip.update({
                "model_id": mid,
                "model_name": m.get("name", mid),
                "provider": m.get("provider", ""),
                "weight": m.get("weight"),
                "source_week": EN_WEEK,
                "week_label": EN_WEEK_LABEL,
                "source_url": f"https://www.genrank.com/en-us/q/{slug}",
                "citations": [{
                    "title": EMOJI_RE.sub("", (cit.get("title") or cit.get("domain") or "")).strip()[:120],
                    "domain": cit.get("domain", ""),
                    "url": cit.get("url", ""),
                } for cit in (resp.get("citations") or [])[:3]],
                "glossary": None,
            })
            clip["glossary"] = glossary_for(clip["sentences"])
            clip["clean_sentence_count"] = len(cleaned)
            clips.append(clip)

        if not clips:
            print("NO CLIP:", slug, file=sys.stderr)
            continue

        # 대표 클립: 1번 엔티티를 담았고 점수가 가장 높은 클립
        def feat_key(c):
            bonus = 2.5 if c.get("has_top_entity") else (0.8 if c.get("has_entity") else 0.0)
            return (c["score"] + bonus, -c["words"])
        clips_sorted = sorted(clips, key=feat_key, reverse=True)
        featured = clips_sorted[0]
        featured_idx = clips.index(featured)

        # 퀴즈: 정답 = 대표 클립의 첫 이름. 오답 보기는 같은 질문의 다른 AI 답이 1번으로 꼽은 이름들
        answer = display_name(featured["answer_entity"]["name"])
        answer_raw = featured["answer_entity"]["name"]

        GENERIC = {"spf", "with", "for", "and", "the", "pack", "best", "free", "plus", "pro", "max",
                   "mini", "series", "edition", "soft", "drink", "product", "2025", "2026", "inch", "men's",
                   "women's", "new", "classic", "original"}

        def _tokens(x):
            return {t for t in re.split(r"[^a-z0-9]+", norm(display_name(x))) if len(t) >= 4 and t not in GENERIC}

        def similar(a, b):
            na, nb = norm(display_name(a)), norm(display_name(b))
            if na == nb or na in nb or nb in na:
                return True
            return bool(_tokens(a) & _tokens(b))

        first_names = []
        other_names = []
        for c in clips:
            for e in c["mentioned"]:
                nm = e["name"]
                if similar(nm, answer_raw):
                    continue
                if e.get("rank") == 1:
                    if not any(similar(nm, x) for x in first_names):
                        first_names.append(nm)
                else:
                    if not any(similar(nm, x) for x in other_names):
                        other_names.append(nm)
        options_raw = [answer_raw]
        for pool in (first_names, other_names, [e["name"] for e in cat["rankings_en"]]):
            for nm in pool:
                if len(options_raw) >= 3:
                    break
                if not any(similar(nm, o) for o in options_raw):
                    options_raw.append(nm)
        # 같은 카테고리 상위 브랜드에서도 채우지 못하면 이름만 다른 것으로 보충
        for e in cat["rankings_en"]:
            if len(options_raw) >= 3:
                break
            if not any(norm(display_name(e["name"])) == norm(display_name(o)) for o in options_raw):
                options_raw.append(e["name"])
        options = [display_name(x) for x in options_raw[:3]]
        # 결정적 순서(알파벳)로 섞음
        options_sorted = sorted(options, key=lambda x: norm(x))
        correct_letter = "ABC"[options_sorted.index(answer)]

        level = question_level(featured["sentences"])
        qout = {
            "id": idx + 1,
            "slug": slug,
            "text": q["text"],
            "category": ckey,
            "category_name_en": cat["name_en"],
            "category_name_ko": cat["name_ko"],
            "theme": cat["theme"],
            "level": level,
            "url_en": f"https://www.genrank.com/en-us/q/{slug}",
            "url_ko_category": cat["url_ko"],
            "week_en": EN_WEEK,
            "week_label_en": EN_WEEK_LABEL,
            "methodology_en": r.get("methodology_version"),
            "featured": featured_idx,
            "quiz": {
                "answer": answer,
                "options": options_sorted,
                "correct_letter": correct_letter,
                "prompt": "이 발췌에서 AI가 가장 먼저 언급한 이름은?",
            },
            "coda": {
                "en_cat_top": cat["rankings_en"][0],
                "ko_cat_top": cat["rankings_ko"][0],
                "rankings_en": cat["rankings_en"][:3],
                "rankings_ko": cat["rankings_ko"][:3],
                "week_en": cat["week_en"],
                "week_ko": cat["week_ko"],
                "week_label_en": EN_WEEK_LABEL,
                "week_label_ko": KO_WEEK_LABEL,
                "url_en": cat["url_en"],
                "url_ko": cat["url_ko"],
                "ko_question_available": False,
            },
            "clips": clips,
            "clips_total": len(r["responses"]),
        }
        questions_out.append(qout)
        cat["questions"].append(slug)
        report_rows.append({
            "id": qout["id"], "slug": slug, "level": level,
            "featured_model": featured["model_name"], "words": featured["words"],
            "seconds": featured["seconds"], "answer": answer,
            "options": options_sorted, "score": featured["score"],
            "clip": " ".join(featured["sentences"]),
            "clips": len(clips),
            "has_entity": featured.get("has_entity"),
        })

    # meta
    run_en = next((x for x in runs_en if x["week_start"] == EN_WEEK), None)
    run_ko = next((x for x in runs_ko if x["week_start"] == KO_WEEK), None)
    meta = {
        "app": "They said",
        "edition": EDITION,
        "en_edition_tag": EN_EDITION_TAG,
        "en_week": EN_WEEK,
        "en_week_label": EN_WEEK_LABEL,
        "ko_week": KO_WEEK,
        "ko_week_label": KO_WEEK_LABEL,
        "en_methodology": categories_out[0].get("methodology_en") if categories_out else None,
        "ko_methodology": categories_out[0].get("methodology_ko") if categories_out else None,
        "en_run": {k: run_en.get(k) for k in ("week_start", "status", "questions_total", "questions_completed", "completed_at")} if run_en else None,
        "ko_run": {k: run_ko.get(k) for k in ("week_start", "status", "questions_total", "questions_completed", "completed_at")} if run_ko else None,
        "themes": THEME_INFO,
        "counts": {
            "categories": len(categories_out),
            "questions": len(questions_out),
            "clips": sum(len(q["clips"]) for q in questions_out),
        },
        "source_name": "GenRank.com",
        "fetched_at_kst": json.loads((RAW / "fetch-summary.json").read_text(encoding="utf-8")).get("last_run_at"),
    }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "categories.json").write_text(json.dumps(categories_out, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "questions.json").write_text(json.dumps(questions_out, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "dataset.json").write_text(json.dumps({
        "meta": meta, "categories": categories_out, "questions": questions_out,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # 품질 리포트 (사람이 검수용)
    lines = ["# They said — 대표 클립 품질 리포트", "",
             "규칙 기반 추출(`scripts/derive_dataset.py`) 결과. 대표 클립은 퀴즈 정답(첫 이름)을 포함한 2~4문장.", ""]
    for row in report_rows:
        lines.append(f"## {row['id']:02d}. {row['slug']} · {row['level']} · {row['featured_model']} · {row['words']}w/{row['seconds']}s · 정답 {row['answer']} ({'/'.join(row['options'])}) · {row['clips']}clips")
        lines.append(f"> {row['clip']}")
        lines.append("")
    (APP / "docs").mkdir(parents=True, exist_ok=True)
    (APP / "docs" / "clip-report.md").write_text("\n".join(lines), encoding="utf-8")

    levels = {}
    for r in report_rows:
        levels[r["level"]] = levels.get(r["level"], 0) + 1
    print("categories", len(categories_out), "questions", len(questions_out),
          "clips", meta["counts"]["clips"], "levels", levels)


if __name__ == "__main__":
    main()
