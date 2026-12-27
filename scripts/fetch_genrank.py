#!/usr/bin/env python3
"""They said — GenRank.com API v2 캐시 수집 스크립트 (빌드 타임 전용).

v4: 회차(week)별 캐시 구조 — 새 회차가 나오면 기존 자료를 건너뛰지 않고 새 회차 폴더에 받는다.
    OUT/weeks/{week_start}/{lang}/rankings/{key}.json
    OUT/weeks/{week_start}/{lang}/questions/{key}.json
    OUT/weeks/{week_start}/en/qresults/batch-N.json

- API 키는 환경변수 GENRANK_API_KEY 에서만 읽는다. 파일·로그·출력에 쓰지 않는다.
- 사용 라우트 (전부 GET):
    /runs?language=en|ko
    /categories/{key}/rankings?language=en&limit=5&week=2026-11-29
    /categories/{key}/questions?language=en&limit=5
    /categories/{key}/rankings?language=ko&limit=3&week=2026-12-20
    /questions/results?language=en&slugs=...   (질문당 1건씩 일·월 한도 차감)
- 같은 회차·같은 파일이 이미 있으면 건너뛴다(중단 후 재개). 단, 회차가 다르면 새로 받는다.
  v3 이전 평면 캐시(OUT/en/rankings 등)가 있고 그 파일의 week_start 가 요청 회차와 같으면
  새 회차 폴더로 복사해 재사용한다(같은 회차를 두 번 받지 않음).
- 분당 30건 제한을 지키기 위해 요청 간격을 두고, X-RateLimit-Remaining /
  X-Quota-Remaining 헤더를 확인하며 429 Retry-After 를 따른다.

사용:
    python3 scripts/fetch_genrank.py weeks
    python3 scripts/fetch_genrank.py phase1
    python3 scripts/fetch_genrank.py phase2
    python3 scripts/fetch_genrank.py phase1 --latest           # /runs 확인 후 최신 회차로 바로 수집(2요청 추가)
    python3 scripts/fetch_genrank.py phase1 --week-start 2026-12-27 --lang ko
    python3 scripts/fetch_genrank.py phase1 --force            # 같은 회차라도 다시 받기
"""
import argparse
import json
import os
import shutil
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

DEFAULT_EN_WEEK = "2026-11-29"   # 미국판 12월 월간 에디션 (2026-11-29 회차)
DEFAULT_KO_WEEK = "2026-12-20"   # 한국판 주간 (2026-52, 2026-12-20 회차)
EN_WEEK = DEFAULT_EN_WEEK
KO_WEEK = DEFAULT_KO_WEEK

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
            except Exception as e:  # network timeout etc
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


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def file_week_is(path: Path, week: str, kind: str = "") -> bool:
    """파일이 요청한 회차의 응답인지 확인. 회차 필드가 없는 질문 목록은 별도 처리."""
    d = read_json(path)
    if not isinstance(d, dict):
        return False
    if d.get("week_start"):
        return d.get("week_start") == week
    if isinstance(d.get("meta"), dict) and d["meta"].get("week_start"):
        return d["meta"]["week_start"] == week
    if kind == "qresults":
        results = d.get("results") or []
        weeks = {r.get("week_start") for r in results if r.get("week_start")}
        return bool(weeks) and weeks == {week}
    if kind == "questions":
        # 질문 목록 라우트는 회차 파라미터가 없다. 호출부에서 같은 언어의 기준 회차를 넘겨 판단한다.
        return bool(d.get("questions"))
    return False


def legacy_week(lang: str):
    """v3 평면 캐시(OUT/{lang}/rankings/*.json)의 회차를 읽어 온다."""
    p = OUT / lang / "rankings" / f"{CATEGORIES[0]}.json"
    d = read_json(p)
    return (d or {}).get("week_start")


def week_path(week: str, lang: str, kind: str, name: str) -> Path:
    return OUT / "weeks" / week / lang / kind / name


def legacy_path(lang: str, kind: str, name: str) -> Path:
    return OUT / lang / kind / name


def cached_or_reused(dest: Path, legacy: Path, week: str, kind: str, legacy_reuse: bool = True) -> bool:
    """dest(회차 폴더)에 이미 있으면 True. 없고 legacy 가 같은 회차면 dest 로 복사하고 True."""
    if exists(dest):
        return True
    if legacy_reuse and exists(legacy) and file_week_is(legacy, week, kind):
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(legacy, dest)
        print(f"  [reuse] {dest.relative_to(OUT)} ← {legacy.relative_to(OUT)} ({week})", flush=True)
        return True
    return False


def fetch_weeks(c: Client, write=True):
    """GET /runs 로 언어별 최신 completed 회차를 확인 (2요청) → weeks.json."""
    info = {}
    for lang in ("en", "ko"):
        d = c.get("/runs", {"language": lang})
        if write:
            save(OUT.parent / f"runs_{lang}.json", d)
            save(OUT / f"runs_{lang}.json", d)
        runs = d.get("runs") or []
        done = sorted(r["week_start"] for r in runs if r.get("status") == "completed" and r.get("week_start"))
        info[f"{lang}_week"] = done[-1] if done else None
        info[f"{lang}_completed_runs"] = len(done)
    en_w = info.get("en_week") or EN_WEEK
    ko_w = info.get("ko_week") or KO_WEEK
    info["en_week"] = en_w
    info["ko_week"] = ko_w
    ed_date = date.fromisoformat(en_w) + timedelta(days=2)
    info.update({
        "en_week_label": f"{en_w} 회차 · {ed_date.month}월 월간 에디션",
        "ko_week_label": f"{ko_w} 주간",
        "quota_remaining": c.quota_remaining,
        "quota_month_remaining": c.month_remaining,
        "checked_at_kst": datetime.now(KST).isoformat(timespec="seconds"),
        "cache_layout": "weeks/{week}/{lang}/{kind}",
    })
    if write:
        save(OUT / "weeks.json", info)
    return info


def main():
    global EN_WEEK, KO_WEEK
    ap = argparse.ArgumentParser(description="GenRank API v2 → They said 회차별 캐시")
    ap.add_argument("phase", nargs="?", default="phase1", choices=["weeks", "phase1", "phase2"])
    ap.add_argument("--latest", action="store_true", help="수집 전 /runs 로 최신 completed 회차 확인 (2요청)")
    ap.add_argument("--week-start", default=None, help="이 회차(YYYY-MM-DD)를 지정해 수집")
    ap.add_argument("--lang", choices=["ko", "en"], default="ko", help="--week-start 를 어느 언어 회차에 적용할지 (기본 ko)")
    ap.add_argument("--force", action="store_true", help="같은 회차 캐시도 무시하고 다시 받기")
    args = ap.parse_args()

    # 회차 결정: 환경변수 → weeks.json → 기본값 → 명령행
    wk_file = OUT / "weeks.json"
    wk = read_json(wk_file) or {}
    EN_WEEK = os.environ.get("GENRANK_EN_WEEK") or wk.get("en_week") or DEFAULT_EN_WEEK
    KO_WEEK = os.environ.get("GENRANK_KO_WEEK") or wk.get("ko_week") or DEFAULT_KO_WEEK
    if args.week_start:
        if args.lang == "ko":
            KO_WEEK = args.week_start
        else:
            EN_WEEK = args.week_start

    c = Client()
    if args.latest or args.phase == "weeks":
        info = fetch_weeks(c)
        EN_WEEK = info.get("en_week") or EN_WEEK
        KO_WEEK = info.get("ko_week") or KO_WEEK
        print("weeks:", json.dumps(info, ensure_ascii=False), flush=True)
        if args.phase == "weeks":
            _write_summary(c, args.phase)
            print(f"DONE phase=weeks requests={c.used} quota_remaining={c.quota_remaining} month_remaining={c.month_remaining}")
            return

    print(f"phase={args.phase} categories={len(CATEGORIES)} out={OUT} en_week={EN_WEEK} ko_week={KO_WEEK}", flush=True)

    if args.phase == "phase1":
        # 카테고리 목록은 캐시가 없으면 1회씩 받아 둔다 (GitHub Actions 갱신용 · 각 1요청)
        if not exists(OUT.parent / "categories_en.json"):
            save(OUT.parent / "categories_en.json", c.get("/categories", {"language": "en", "limit": 1000}))
        if not exists(OUT.parent / "categories_ko.json"):
            save(OUT.parent / "categories_ko.json", c.get("/categories", {"language": "ko", "limit": 1000}))
        cats_en = {x["key"]: x for x in json.loads((OUT.parent / "categories_en.json").read_text())["categories"]}
        cats_ko = {x["key"]: x for x in json.loads((OUT.parent / "categories_ko.json").read_text())["categories"]}
        for key in CATEGORIES:
            assert key in cats_en and key in cats_ko, f"category key missing: {key}"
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

        legacy_en = legacy_week("en")
        legacy_ko = legacy_week("ko")
        counts = {"reused": 0, "fetched": 0}
        for key in CATEGORIES:
            # en rankings (월간 에디션 · EN_WEEK)
            dest = week_path(EN_WEEK, "en", "rankings", f"{key}.json")
            leg = legacy_path("en", "rankings", f"{key}.json")
            if args.force or not cached_or_reused(dest, leg, EN_WEEK, "rankings", legacy_en == EN_WEEK):
                d = c.get(f"/categories/{key}/rankings", {"language": "en", "week": EN_WEEK, "limit": 5})
                save(dest, d)
                counts["fetched"] += 1
                print(f"  en rankings {key}: week={EN_WEEK} {len(d.get('rankings', []))}", flush=True)
            else:
                counts["reused"] += 1
            # en questions (질문 목록은 회차 파라미터 없음 · en 기준 회차가 같으면 재사용)
            dest_q = week_path(EN_WEEK, "en", "questions", f"{key}.json")
            leg_q = legacy_path("en", "questions", f"{key}.json")
            if args.force or not cached_or_reused(dest_q, leg_q, EN_WEEK, "questions", legacy_en == EN_WEEK):
                d = c.get(f"/categories/{key}/questions", {"language": "en", "limit": 5})
                save(dest_q, d)
                counts["fetched"] += 1
                print(f"  en questions {key}: {len(d.get('questions', []))}", flush=True)
            else:
                counts["reused"] += 1
            # ko rankings (주간 · KO_WEEK)
            dest_k = week_path(KO_WEEK, "ko", "rankings", f"{key}.json")
            leg_k = legacy_path("ko", "rankings", f"{key}.json")
            if args.force or not cached_or_reused(dest_k, leg_k, KO_WEEK, "rankings", legacy_ko == KO_WEEK):
                d = c.get(f"/categories/{key}/rankings", {"language": "ko", "week": KO_WEEK, "limit": 3})
                save(dest_k, d)
                counts["fetched"] += 1
                print(f"  ko rankings {key}: week={KO_WEEK} {len(d.get('rankings', []))}", flush=True)
            else:
                counts["reused"] += 1
        print(f"phase1 cache: fetched={counts['fetched']} reused={counts['reused']}", flush=True)

    elif args.phase == "phase2":
        sel_path = OUT / "selection.json"
        sel = json.loads(sel_path.read_text(encoding="utf-8"))
        slugs = [s["slug"] for s in sel["questions"]]
        batch_dir = OUT / "weeks" / EN_WEEK / "en" / "qresults"
        batch_dir.mkdir(parents=True, exist_ok=True)
        legacy_dir = OUT / "en" / "qresults"
        # 50개씩 묶음 (질문 1개당 1건 차감)
        for i in range(0, len(slugs), 50):
            chunk = slugs[i:i + 50]
            n = i // 50 + 1
            fp = batch_dir / f"batch-{n}.json"
            leg = legacy_dir / f"batch-{n}.json"
            if not args.force and cached_or_reused(fp, leg, EN_WEEK, "qresults", True):
                print(f"  batch {n} exists/reused for {EN_WEEK}, skip", flush=True)
                continue
            d = c.get("/questions/results", {"language": "en", "slugs": ",".join(chunk)})
            save(fp, d)
            got = [r["question"]["slug"] for r in d.get("results", [])]
            print(f"  batch {n}: requested {len(chunk)} got {len(got)} missing={d.get('missing')} quota_remaining={c.quota_remaining}", flush=True)
    else:
        sys.exit("unknown phase")

    _write_summary(c, args.phase)
    print(f"DONE phase={args.phase} requests={c.used} quota_remaining={c.quota_remaining} month_remaining={c.month_remaining}")


def _write_summary(c: Client, phase: str):
    """실행 기록 (키 없음)."""
    logp = OUT / "fetch-log.jsonl"
    logp.parent.mkdir(parents=True, exist_ok=True)
    with logp.open("a", encoding="utf-8") as f:
        for row in c.log:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    summary_path = OUT / "fetch-summary.json"
    prev = read_json(summary_path) or {}
    prev.update({
        "last_phase": phase,
        "last_run_at": datetime.now(KST).isoformat(timespec="seconds"),
        "requests_this_run": c.used,
        "quota_remaining": c.quota_remaining,
        "quota_month_remaining": c.month_remaining,
    })
    save(summary_path, prev)


if __name__ == "__main__":
    main()
