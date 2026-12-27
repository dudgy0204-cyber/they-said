#!/usr/bin/env python3
"""They said — 저장된 새 주간 회차 API 응답 → data/they-said/weekly-update.json.

2026-12-27 주간(한국판)은 일요일 기본 한도(10/분 · 100/일) 때문에 30개 카테고리를
전부 다시 받지 않았고, 이미 저장된 3개 라면 질문 응답 + 라면·간편식 카테고리 순위만 있다.
이 스크립트는 그 저장본에서 숫자를 그대로 계산해 '이번 주 실제 변화' 카드에 쓸 JSON 을 만든다.
추정·수기 입력 0건. 새 회차 폴더가 더 생기면 --raw-dir 로 지정해 다시 실행할 수 있다.

사용:
    python3 scripts/derive_weekly_update.py \
      --raw-dir ../../downloads/genrank-2027/data/week_2026-12-27
"""
import argparse
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
WS = ROOT.parents[1]
KST = timezone(timedelta(hours=9))
DEFAULT_RAW = WS / "downloads" / "genrank-2027" / "data" / "week_2026-12-27"
DEFAULT_DATASET = ROOT / "data" / "they-said" / "dataset.json"
DEFAULT_OUT = ROOT / "data" / "they-said" / "weekly-update.json"
CATEGORY_KEY = "products-food-instant"
RANKING_FILE = "ramen_ko_rankings.json"
QUESTION_FILES = [
    "instant-noodles-ready-meals-ko.json",
    "food-instant-best-spicy-ramen.json",
    "food-instant-best-diet-meal.json",
]
SODIUM_MG_RE = re.compile(r"나트륨[^.\n]{0,45}?\d[\d,]*\s*(?:mg|밀리그램)", re.I)


def rank_change(prev_rank, rank):
    if prev_rank is None:
        return "이전 회차 순위 없음"
    if prev_rank == rank:
        return f"{rank}위 유지"
    d = prev_rank - rank
    arrow = f"▲{d}" if d > 0 else f"▼{-d}"
    return f"{prev_rank}위 → {rank}위 ({arrow})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", default=str(DEFAULT_RAW))
    ap.add_argument("--dataset", default=str(DEFAULT_DATASET))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    raw = Path(args.raw_dir)
    ds = json.loads(Path(args.dataset).read_text(encoding="utf-8"))
    cat = next(c for c in ds["categories"] if c["key"] == CATEGORY_KEY)
    prev_rows = {r["name"]: r for r in cat["rankings_ko"]}

    rk = json.loads((raw / RANKING_FILE).read_text(encoding="utf-8"))
    week = rk.get("week_start")
    prev_week = rk.get("previous_week")
    rankings = rk.get("rankings") or []

    ranking_rows = []
    for r in rankings[:5]:
        p = prev_rows.get(r["name"])
        prev_score = p["score"] if p else None
        delta = round(r["score"] - prev_score, 4) if prev_score is not None else None
        ranking_rows.append({
            "rank": r["rank"],
            "name": r["name"],
            "score": round(r["score"], 4),
            "previous_rank": r.get("previous_rank"),
            "previous_score": round(prev_score, 4) if prev_score is not None else None,
            "score_delta": delta,
            "rank_change": rank_change(r.get("previous_rank"), r["rank"]),
            "url": f"https://www.genrank.com/ko-kr/e/{quote(r['slug'])}",
        })

    movers = []
    for r in rankings[:10]:
        pr = r.get("previous_rank")
        if pr is None or pr == r["rank"]:
            continue
        p = prev_rows.get(r["name"])
        prev_score = p["score"] if p else None
        movers.append({
            "name": r["name"],
            "rank": r["rank"],
            "previous_rank": pr,
            "score": round(r["score"], 4),
            "previous_score": round(prev_score, 4) if prev_score is not None else None,
            "rank_change": rank_change(pr, r["rank"]),
            "move": pr - r["rank"],
            "url": f"https://www.genrank.com/ko-kr/e/{quote(r['slug'])}",
        })
    movers.sort(key=lambda x: (-abs(x["move"]), x["rank"]))

    # 새 회차에 저장된 라면 3질문 응답에서 '나트륨 mg 수치'를 적은 답을 센다.
    q_details = []
    total_responses = 0
    sodium_mg_resp = []
    sodium_word_resp = []
    models_all = []
    resp_by_model = {}
    for fn in QUESTION_FILES:
        fp = raw / fn
        if not fp.exists():
            continue
        d = json.loads(fp.read_text(encoding="utf-8"))
        models = {m["model_id"]: m.get("name", m["model_id"]) for m in (d.get("models") or [])}
        for mid, nm in models.items():
            if nm not in models_all:
                models_all.append(nm)
        q = d.get("question") or {}
        q_row = {"slug": q.get("slug"), "text": q.get("text"), "responses": 0, "sodium_mg_responses": 0}
        for resp in d.get("responses") or []:
            txt = resp.get("response_text") or ""
            if not txt:
                continue
            total_responses += 1
            q_row["responses"] += 1
            nm = models.get(resp.get("model_id"), resp.get("model_id"))
            resp_by_model[nm] = resp_by_model.get(nm, 0) + 1
            if "나트륨" in txt:
                sodium_word_resp.append({"question": q.get("slug"), "model": nm})
            matches = SODIUM_MG_RE.findall(txt)
            if matches:
                q_row["sodium_mg_responses"] += 1
                snippet = SODIUM_MG_RE.search(txt).group(0)
                sodium_mg_resp.append({
                    "question": q.get("slug"),
                    "question_ko": q.get("text"),
                    "model": nm,
                    "matches": matches[:6],
                    "snippet": snippet[:160],
                })
        q_details.append(q_row)

    sodium_mg_models = sorted({x["model"] for x in sodium_mg_resp})
    other_models = [m for m in models_all if m not in sodium_mg_models]
    question_check = {
        "questions": len(q_details),
        "responses_total": total_responses,
        "sodium_mg_responses": len(sodium_mg_resp),
        "sodium_mg_models": sodium_mg_models,
        "other_models_sodium_mg_zero": other_models,
        "sodium_word_responses": len(sodium_word_resp),
        "sodium_mg_details": sodium_mg_resp,
        "question_rows": q_details,
        "models": models_all,
    }
    # 나트륨 mg를 적은 모델(Google AI Overviews)을 뺀 나머지 모델이 받은 답변 수 (5곳 × 3질문 = 15)
    question_check["other_models_response_count"] = sum(
        n for nm, n in resp_by_model.items() if nm not in sodium_mg_models
    )
    question_check["responses_by_model"] = resp_by_model

    out = {
        "source_name": "GenRank.com",
        "language": "ko",
        "week_start": week,
        "previous_week": prev_week,
        "methodology_version": rk.get("methodology_version"),
        "generated_at_kst": datetime.now(KST).isoformat(timespec="seconds"),
        "category": {
            "key": CATEGORY_KEY,
            "name_ko": rk.get("category", {}).get("name_ko") or cat["name_ko"],
            "name_en": rk.get("category", {}).get("name_en") or cat["name_en"],
            "url": f"https://www.genrank.com/ko-kr/c/{CATEGORY_KEY}",
            "api": f"GET /categories/{CATEGORY_KEY}/rankings?language=ko&week={week}&limit=3",
        },
        "ranking_rows": ranking_rows,
        "movers": movers,
        "question_check": question_check,
        "source_files": [RANKING_FILE] + [f for f in QUESTION_FILES if (raw / f).exists()],
        "note": ("2026-12-27 주간은 일요일 기본 한도 때문에 이미 받아 둔 라면·간편식 순위 1개와 "
                 "라면 질문 3개 응답만으로 계산했습니다. 30개 주제 전체 갱신은 다음 자동 갱신에서 반영됩니다."),
    }
    out_path = Path(args.out)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {out_path} · week={week} prev={prev_week} · rows={len(ranking_rows)} · sodium_mg={len(sodium_mg_resp)}/{total_responses}")


if __name__ == "__main__":
    main()
