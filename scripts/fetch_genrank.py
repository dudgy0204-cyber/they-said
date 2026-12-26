#!/usr/bin/env python3
"""They said — GenRank.com API v2 캐시 수집 스크립트 (빌드 타임 전용).

- API 키는 환경변수 GENRANK_API_KEY 에서만 읽는다. 파일·로그·출력에 쓰지 않는다.
- 사용 라우트 (전부 GET):
    /categories/{key}/rankings?language=en&limit=5&week=2026-11-29
    /categories/{key}/questions?language=en&limit=5
    /categories/{key}/rankings?language=ko&limit=3&week=2026-12-20
    /questions/results?language=en&slugs=...   (질문당 1건씩 일·월 한도 차감)
- 분당 30건 제한을 지키기 위해 요청 간격을 두고, X-RateLimit-Remaining /
  X-Quota-Remaining 헤더를 확인하며 429 Retry-After 를 따른다.
- 같은 파일이 있으면 건너뛴다(중단 후 재개 가능).

사용:
    python3 fetch_genrank.py phase1     # 30개 카테고리의 en/ko 순위 + en 질문 목록
    python3 fetch_genrank.py phase2     # selection.json 에 고른 질문들의 en 결과 원문
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

BASE = "https://www.genrank.com/api/v2"
KST = timezone(timedelta(hours=9))
def _resolve_out() -> Path:
    """캐시 위치. 로컬 작업공간은 downloads/genrank-2027/data/they-said, GitHub Actions
    체크아웃(저장소 루트)은 .cache/genrank/they-said. GENRANK_CACHE_DIR 로 덮어쓴다."""
    env = os.environ.get("GENRANK_CACHE_DIR")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    ws = here.parents[3] if len(here.parents) > 3 else None
    if ws and (ws / "downloads" / "genrank-2027").exists():
        return ws / "downloads" / "genrank-2027" / "data" / "they-said"
    return here.parents[1] / ".cache" / "genrank" / "they-said"


OUT = _resolve_out()

# 회차: GENRANK_EN_WEEK / GENRANK_KO_WEEK 환경변수 → 캐시의 weeks.json(자동 갱신) → 기본값
DEFAULT_EN_WEEK = "2026-11-29"   # 미국판 12월 월간 에디션 (2026-11-29 회차)
DEFAULT_KO_WEEK = "2026-12-20"   # 한국판 주간 (2026-52, 2026-12-20 회차)
_WEEKS_FILE = OUT / "weeks.json"
_WK = json.loads(_WEEKS_FILE.read_text(encoding="utf-8")) if _WEEKS_FILE.exists() else {}
EN_WEEK = os.environ.get("GENRANK_EN_WEEK") or _WK.get("en_week") or DEFAULT_EN_WEEK
KO_WEEK = os.environ.get("GENRANK_KO_WEEK") or _WK.get("ko_week") or DEFAULT_KO_WEEK

# 일상에서 영어로 듣기 좋은 주제 30개 (categories_en.json / categories_ko.json 교차 확인 완료 · 같은 key 공용)
CATEGORIES = [
    "products-food-instant",
    "products-food-coffee",
    "products-food-breakfast",
    "products-food-snacks",
    "products-food-tea",
    "products-food-softdrinks",
    "products-food-dairy",
    "products-home-appliances-small",
    "products-home-vacuums",
    "products-home-coffee-machines",
    "products-electronics-computers",
    "products-electronics-peripherals",
    "products-electronics-audio",
    "products-electronics-phones",
    "products-electronics-wearables",
    "products-electronics-smarthome",
    "products-beauty-skincare",
    "products-beauty-suncare",
    "products-health-sleep",
    "services-travel-airlines",
    "places-accommodations",
    "places-travel-countries",
    "services-travel-booking",
    "software-lifestyle-translation",
    "software-education-languages",
    "software-entertainment-videostreaming",
    "software-health-fitness",
    "services-fitness-gyms",
    "content-books-selfhelp",
    "products-sports-running",
]

# 분당 30건 한도 → 60초 창에서 최대 26건까지만 보내고 나머지는 대기
WINDOW_MAX = 26
MAX_QUOTA_SPEND = 400  # 오늘 사용 상한 (보수적)


class Client:
    def __init__(self):
        key = os.environ.get("GENRANK_API_KEY")
        if not key:
            sys.exit("GENRANK_API_KEY environment variable is missing.")
        self._key = key
        self.sent = []  # monotonic timestamps in last window
        self.log = []
        self.used = 0
        self.quota_remaining = None
        self.month_remaining = None
        self.start_quota = None

    def _throttle(self):
        now = time.time()
        self.sent = [t for t in self.sent if now - t < 61]
        if len(self.sent) >= WINDOW_MAX:
            wait = 61 - (now - self.sent[0]) + 0.5
            print(f"  [throttle] window full, sleep {wait:.1f}s", flush=True)
            time.sleep(wait)
            now = time.time()
            self.sent = [t for t in self.sent if now - t < 61]
        # 요청 간 최소 간격 1.5s
        if self.sent and now - self.sent[-1] < 1.5:
            time.sleep(1.5 - (now - self.sent[-1]))

    def get(self, path, params):
        if MAX_QUOTA_SPEND is not None and self.start_quota is not None:
            if self.start_quota - (self.quota_remaining or 0) >= MAX_QUOTA_SPEND:
                raise SystemExit("Daily spend cap reached (MAX_QUOTA_SPEND).")

        qs = urllib.parse.urlencode(params, safe=",")
        url = f"{BASE}{path}?{qs}"
        for attempt in range(5):
            self._throttle()
            req = urllib.request.Request(url, headers={
                "Authorization": "Bearer " + self._key,
                "User-Agent": "theysaid-ssg-build/1.0 (+https://www.genrank.com)",
                "Accept": "application/json",
            })
            self.sent.append(time.time())
            try:
                with urllib.request.urlopen(req, timeout=40) as r:
                    h = r.headers
                    body = json.loads(r.read().decode("utf-8"))
                    self.used += 1
                    qr = h.get("X-Quota-Remaining")
                    if qr is not None:
                        self.quota_remaining = int(qr)
                        if self.start_quota is None:
                            self.start_quota = self.quota_remaining + 1  # 이 요청 포함 추정
                    mr = h.get("X-Quota-Month-Remaining")
                    if mr is not None:
                        self.month_remaining = int(mr)
                    rl = h.get("X-RateLimit-Remaining")
                    rl_reset = h.get("X-RateLimit-Reset")
                    if rl is not None and int(rl) <= 1 and rl_reset:
                        wait = max(0, int(rl_reset) - time.time()) + 1
                        print(f"  [ratelimit] remaining={rl}, sleep {wait:.0f}s", flush=True)
                        time.sleep(wait)
                    self.log.append({
                        "path": path, "params": params, "status": 200,
                        "at": datetime.now(KST).isoformat(timespec="seconds"),
                        "quota_remaining": self.quota_remaining,
                    })
                    return body
            except urllib.error.HTTPError as e:
                code = e.code
                payload = {}
                try:
                    payload = json.loads(e.read().decode("utf-8"))
                except Exception:
                    pass
                if code == 429:
                    ra = payload.get("retry_after_seconds") or 30
                    ra = min(float(ra), 300)
                    print(f"  [429] {payload.get('code')}: retry after {ra:.0f}s", flush=True)
                    if payload.get("code") == "QUOTA_EXCEEDED":
                        raise SystemExit(f"Quota exceeded: {payload.get('error')}")
                    time.sleep(ra + 2)
                    continue
                if code in (500, 502, 503, 504):
                    print(f"  [{code}] retry in 5s", flush=True)
                    time.sleep(5)
                    continue
                raise SystemExit(f"HTTP {code} on {path}: {payload.get('error') or payload.get('code')}")
            except Exception as e:  # network timeout etc.
                print(f"  [net] {e}; retry in 5s", flush=True)
                time.sleep(5)
        raise SystemExit(f"Failed after retries: {path}")


def save(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def exists(path: Path):
    return path.exists() and path.stat().st_size > 30


def main():
    phase = sys.argv[1] if len(sys.argv) > 1 else "phase1"
    c = Client()
    print(f"phase={phase} categories={len(CATEGORIES)} out={OUT} en_week={EN_WEEK} ko_week={KO_WEEK}", flush=True)

    if phase == "weeks":
        # /runs 로 언어별 최신 completed 회차를 확인 (2요청) → weeks.json (자동 갱신용)
        info = {}
        for lang in ("en", "ko"):
            d = c.get("/runs", {"language": lang})
            save(OUT.parent / f"runs_{lang}.json", d)
            runs = d.get("runs") or []
            done = sorted(r["week_start"] for r in runs if r.get("status") == "completed" and r.get("week_start"))
            info[f"{lang}_week"] = done[-1] if done else None
            info[f"{lang}_completed_runs"] = len(done)
        en_w = info.get("en_week") or EN_WEEK
        ko_w = info.get("ko_week") or KO_WEEK
        ed_date = date.fromisoformat(en_w) + timedelta(days=2)
        info.update({
            "en_week_label": f"{en_w} 회차 · {ed_date.month}월 월간 에디션",
            "ko_week_label": f"{ko_w} 주간",
            "quota_remaining": c.quota_remaining,
            "quota_month_remaining": c.month_remaining,
            "checked_at_kst": datetime.now(KST).isoformat(timespec="seconds"),
        })
        save(OUT / "weeks.json", info)
        print("weeks:", json.dumps(info, ensure_ascii=False), flush=True)

    elif phase == "phase1":
        # 카테고리 목록은 캐시가 없으면 1회씩 받아 둔다 (GitHub Actions 갱신용 · 각 1요청)
        if not (OUT.parent / "categories_en.json").exists():
            save(OUT.parent / "categories_en.json", c.get("/categories", {"language": "en", "limit": 1000}))
        if not (OUT.parent / "categories_ko.json").exists():
            save(OUT.parent / "categories_ko.json", c.get("/categories", {"language": "ko", "limit": 1000}))
        cats_en = {x["key"]: x for x in json.loads((OUT.parent / "categories_en.json").read_text())["categories"]}
        cats_ko = {x["key"]: x for x in json.loads((OUT.parent / "categories_ko.json").read_text())["categories"]}
        for key in CATEGORIES:
            assert key in cats_en and key in cats_ko, f"category key missing: {key}"
        # 카테고리 메타 (API 호출 없음 — 이미 캐시된 목록에서)
        meta = []
        for key in CATEGORIES:
            e, k = cats_en[key], cats_ko[key]
            meta.append({
                "key": key,
                "name_en": e["name_en"], "name_ko": k["name_ko"], "name_ja": e["name_ja"],
                "level": e["level"], "parent_key": e["parent_key"],
                "questions_en": e["questions"], "questions_ko": k["questions"],
                "leaders_en": [{f: x[f] for f in ("slug", "name", "score")} for x in (e.get("leaders") or [])],
                "leaders_ko": [{f: x[f] for f in ("slug", "name", "score")} for x in (k.get("leaders") or [])],
                "url_en": f"https://www.genrank.com/en-us/c/{key}",
                "url_ko": f"https://www.genrank.com/ko-kr/c/{key}",
            })
        save(OUT / "categories.json", {"en_week": EN_WEEK, "ko_week": KO_WEEK, "categories": meta})

        for key in CATEGORIES:
            f1 = OUT / "en" / "rankings" / f"{key}.json"
            if not exists(f1):
                d = c.get(f"/categories/{key}/rankings", {"language": "en", "week": EN_WEEK, "limit": 5})
                save(f1, d)
                print(f"  en rankings {key}: {len(d.get('rankings', []))}", flush=True)
            f2 = OUT / "en" / "questions" / f"{key}.json"
            if not exists(f2):
                d = c.get(f"/categories/{key}/questions", {"language": "en", "limit": 5})
                save(f2, d)
                print(f"  en questions {key}: {len(d.get('questions', []))}", flush=True)
            f3 = OUT / "ko" / "rankings" / f"{key}.json"
            if not exists(f3):
                d = c.get(f"/categories/{key}/rankings", {"language": "ko", "week": KO_WEEK, "limit": 3})
                save(f3, d)
                print(f"  ko rankings {key}: {len(d.get('rankings', []))}", flush=True)

    elif phase == "phase2":
        sel_path = OUT / "selection.json"
        sel = json.loads(sel_path.read_text(encoding="utf-8"))
        slugs = [s["slug"] for s in sel["questions"]]
        batch_dir = OUT / "en" / "qresults"
        batch_dir.mkdir(parents=True, exist_ok=True)
        # 50개씩 묶음 (질문 1개당 1건 차감)
        for i in range(0, len(slugs), 50):
            chunk = slugs[i:i + 50]
            fp = batch_dir / f"batch-{i // 50 + 1}.json"
            if exists(fp):
                print(f"  batch {i // 50 + 1} exists, skip", flush=True)
                continue
            d = c.get("/questions/results", {"language": "en", "slugs": ",".join(chunk)})
            save(fp, d)
            got = [r["question"]["slug"] for r in d.get("results", [])]
            print(f"  batch {i // 50 + 1}: requested {len(chunk)} got {len(got)} missing={d.get('missing')} quota_remaining={c.quota_remaining}", flush=True)
    else:
        sys.exit("unknown phase")

    # 실행 기록 (키 없음)
    logp = OUT / "fetch-log.jsonl"
    with logp.open("a", encoding="utf-8") as f:
        for row in c.log:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    summary_path = OUT / "fetch-summary.json"
    prev = json.loads(summary_path.read_text()) if summary_path.exists() else {}
    prev.update({
        "last_phase": phase,
        "last_run_at": datetime.now(KST).isoformat(timespec="seconds"),
        "requests_this_run": c.used,
        "quota_remaining": c.quota_remaining,
        "quota_month_remaining": c.month_remaining,
    })
    save(summary_path, prev)
    print(f"DONE phase={phase} requests={c.used} quota_remaining={c.quota_remaining} month_remaining={c.month_remaining}")


if __name__ == "__main__":
    main()
