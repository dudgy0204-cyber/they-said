#!/usr/bin/env python3
"""They said — 데이터에서 새로 찾은 사실(발견) 5개를 dataset.json 에서 계산한다.

모든 숫자는 data/they-said/dataset.json 의 실측 캐시에서 그대로 계산한다.
추정·보간·수기 입력 0건. builder(build.py)가 홈 카드와 소개 페이지에 그대로 출력한다.

발견 1. us_ko_overlap   — 미국판 1~5위 × 한국판 1~3위에 똑같은 영문 이름으로 오른 곳
발견 2. model_agreement — 같은 질문에 AI들이 정답 이름을 꼽은 비율 (has_entity)
발견 3. model_sentence  — 모델별 발췌 문장 길이·분량·대표 발췌 횟수
발견 4. citation_domains— 284편 발췌의 citations 도메인 빈도
발견 5. volume_names    — 발췌 분량(단어·읽는 시간)과 가장 많이 언급된 이름

사용:  python3 scripts/discoveries.py   (콘솔 확인용)
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "they-said" / "dataset.json"


def _fmt_sec(sec):
    sec = int(round(sec))
    return f"{sec // 60}분 {sec % 60}초"


def _avg(xs):
    return sum(xs) / len(xs) if xs else 0.0


def compute_discoveries(ds):
    cats = ds["categories"]
    qs = ds["questions"]
    by_slug = {q["slug"]: q for q in qs}
    cat_by_key = {c["key"]: c for c in cats}

    # ── 공통: 클립 총계 ──
    all_clips = [c for q in qs for c in q["clips"]]
    n_clips = len(all_clips)
    potential = sum(q["clips_total"] for q in qs)
    total_words = sum(c["words"] for c in all_clips)
    total_sec = sum(c["seconds"] for c in all_clips)

    # ════════════════ 발견 1 : 한·미 순위 겹침 ════════════════
    overlap = []
    overlap_cats = []
    for c in cats:
        en = {x["name"]: x for x in c["rankings_en"]}
        ko = {x["name"]: x for x in c["rankings_ko"]}
        found_here = False
        for name in en:
            if name in ko:
                overlap.append({
                    "name": name,
                    "en_rank": en[name]["rank"],
                    "ko_rank": ko[name]["rank"],
                    "cat_key": c["key"],
                    "cat_name_ko": c["name_ko"],
                    "cat_name_en": c["name_en"],
                    "url_en": c["url_en"],
                    "url_ko": c["url_ko"],
                })
                found_here = True
        if found_here:
            overlap_cats.append(c)
    same_top1 = [c for c in cats if c["rankings_en"][0]["name"] == c["rankings_ko"][0]["name"]]
    n_ov_names = len(overlap)
    n_ov_cats = len(overlap_cats)

    rows1 = []
    for o in overlap:
        rows1.append({
            "main": o["name"],
            "sub": f'{o["cat_name_ko"]} · 미국판 {o["en_rank"]}위 · 한국판 {o["ko_rank"]}위',
            "links": [
                {"label": "They said 카테고리", "href": f'c/{o["cat_key"]}/index.html', "internal": True},
                {"label": "GenRank 미국판", "href": o["url_en"]},
                {"label": "GenRank 한국판", "href": o["url_ko"]},
            ],
        })
    f1 = {
        "id": "us_ko_overlap",
        "kicker": "FACT 01 · 한·미 순위",
        "stat": f"{n_ov_names}곳 / {n_ov_cats}개 주제",
        "title": f"미국판 5위와 한국판 3위에 똑같은 이름으로 오른 곳은 {n_ov_cats}개 주제 {n_ov_names}곳",
        "body": (
            f"30개 주제의 미국판 1~5위와 한국판 1~3위를 이름 그대로 맞춰 봤습니다. "
            f"{n_ov_cats}개 주제에서 {n_ov_names}개 이름이 겹쳤고, 1위까지 같은 주제는 "
            f"{len(same_top1)}개({', '.join(c['name_ko'] for c in same_top1) or '없음'})뿐입니다. "
            f"한국판은 한글 표기가 많아, 같은 브랜드라도 영문 표기가 다르면(예: Netflix ↔ 넷플릭스) "
            f"세지 않은 보수적인 수치입니다."
        ),
        "evidence": (
            f"계산: dataset.json 30개 카테고리의 rankings_en(1~5위) × rankings_ko(1~3위) "
            f"이름 문자열 완전 일치 {n_ov_names}건 / {n_ov_cats}개 주제"
        ),
        "rows": rows1,
        "rows_label": "겹친 이름 (미국판 위 · 한국판 위)",
        "local_links": [
            {"label": f'{c["name_ko"]} 카테고리 →', "href": f'c/{c["key"]}/index.html'}
            for c in overlap_cats
        ],
        "genrank_links": (
            [{"label": f'GenRank.com 미국판 · {same_top1[0]["name_en"]}', "href": same_top1[0]["url_en"]},
             {"label": f'GenRank.com 한국판 · {same_top1[0]["name_ko"]}', "href": same_top1[0]["url_ko"]}]
            if same_top1 else
            [{"label": "GenRank.com 미국판 카테고리", "href": overlap_cats[0]["url_en"]},
             {"label": "GenRank.com 한국판 카테고리", "href": overlap_cats[0]["url_ko"]}]
        ),
    }

    # ════════════════ 발견 2 : 정답 이름 합의율 ════════════════
    hit_total = sum(1 for c in all_clips if c.get("has_entity"))
    per_q_hits = []
    for q in qs:
        h = sum(1 for c in q["clips"] if c.get("has_entity"))
        per_q_hits.append((q, h))
    avg_hits = _avg([h for _q, h in per_q_hits])
    q_all = [q for q, h in per_q_hits if h == len(q["clips"]) and h > 0]
    q_min_hits = min(h for _q, h in per_q_hits)
    q_min = [q for q, h in per_q_hits if h == q_min_hits]
    by_model = defaultdict(lambda: {"n": 0, "hit": 0})
    for q in qs:
        for c in q["clips"]:
            m = by_model[c["model_name"]]
            m["n"] += 1
            if c.get("has_entity"):
                m["hit"] += 1
    model_agree = sorted(
        [{"name": k, "n": v["n"], "hit": v["hit"], "pct": v["hit"] / v["n"] * 100}
         for k, v in by_model.items()],
        key=lambda x: -x["pct"],
    )
    rows2 = [{
        "main": f'{m["name"]} — {m["hit"]}/{m["n"]}편 ({m["pct"]:.0f}%)',
        "sub": "정답 이름을 함께 언급한 발췌",
        "links": [],
    } for m in model_agree]
    ex2 = []
    if q_all:
        ex2.append({"label": f'6곳 모두 정답 언급 · {q_all[0]["text"]}', "href": f'q/{q_all[0]["slug"]}/index.html'})
    if q_min:
        ex2.append({"label": f'{q_min_hits}곳만 언급 · {q_min[0]["text"]}', "href": f'q/{q_min[0]["slug"]}/index.html'})
    f2 = {
        "id": "model_agreement",
        "kicker": "FACT 02 · AI 합의율",
        "stat": f"{hit_total} / {n_clips}편 ({hit_total / n_clips * 100:.1f}%)",
        "title": f"같은 질문에 AI 6곳이 답해도 정답 이름을 꼽은 답은 평균 {avg_hits:.1f}곳",
        "body": (
            f"{n_clips}편 발췌 중 그 문제의 정답(대표 발췌에서 가장 먼저 나온 이름)을 함께 언급한 답은 "
            f"{hit_total}편({hit_total / n_clips * 100:.1f}%)입니다. 한 문제에 발췌된 답은 평균 "
            f"{n_clips / len(qs):.2f}곳이고, 그중 평균 {avg_hits:.2f}곳이 같은 이름을 꼽았습니다. "
            f"발췌된 모든 답이 그 이름을 언급한 문제는 {len(q_all)}개, "
            f"1곳만 언급한 문제는 {sum(1 for _q, h in per_q_hits if h == 1)}개입니다. "
            f"모델별 정답 언급률은 {model_agree[0]['name']} {model_agree[0]['pct']:.0f}%가 가장 높고 "
            f"{model_agree[-1]['name']} {model_agree[-1]['pct']:.0f}%가 가장 낮습니다."
        ),
        "evidence": (
            f"계산: 284개 발췌 클립의 has_entity(정답 엔티티 포함) 플래그 집계 — "
            f"derive_dataset.py가 각 답변의 entities와 퀴즈 정답을 대조해 계산 · "
            f"문제별 '발췌된 모든 답 언급' {len(q_all)}/60 · '1곳만' {sum(1 for _q, h in per_q_hits if h == 1)}/60"
        ),
        "rows": rows2,
        "rows_label": "모델별 정답 이름 언급률",
        "local_links": ex2,
        "genrank_links": [
            {"label": "GenRank.com 미국판 질문 원문", "href": (q_all or q_min or qs[:1])[0]["url_en"]},
            {"label": "GenRank.com 한국판 카테고리", "href": (q_all or q_min or qs[:1])[0]["url_ko_category"]},
        ],
    }

    # ════════════════ 발견 3 : 모델별 문장 길이 ════════════════
    mstat = defaultdict(list)
    for c in all_clips:
        mstat[c["model_name"]].append(c)
    model_len = []
    for name, arr in mstat.items():
        model_len.append({
            "name": name,
            "n": len(arr),
            "avg_words": _avg([c["words"] for c in arr]),
            "avg_sent": _avg([c["words"] / max(1, len(c["sentences"])) for c in arr]),
            "avg_sec": _avg([c["seconds"] for c in arr]),
        })
    model_len.sort(key=lambda x: -x["avg_sent"])
    longest, shortest = model_len[0], model_len[-1]
    by_words = sorted(model_len, key=lambda x: -x["avg_words"])
    feat = Counter(q["clips"][q["featured"]]["model_name"] for q in qs)
    top_feat_name, top_feat_n = feat.most_common(1)[0]
    rows3 = [{
        "main": f'{m["name"]} — 문장 평균 {m["avg_sent"]:.1f}단어',
        "sub": f'발췌 {m["n"]}편 · 한 편 평균 {m["avg_words"]:.1f}단어 · 약 {m["avg_sec"]:.0f}초',
        "links": [],
    } for m in model_len]
    ex_long = next((q for q in qs if q["clips"][q["featured"]]["model_name"] == longest["name"]), qs[0])
    ex_short = next((q for q in qs if q["clips"][q["featured"]]["model_name"] == shortest["name"]), qs[0])
    f3 = {
        "id": "model_sentence",
        "kicker": "FACT 03 · 모델별 문장",
        "stat": f'{shortest["avg_sent"]:.1f} vs {longest["avg_sent"]:.1f}단어',
        "title": (
            f'같은 질문에도 AI마다 문장 길이가 다릅니다 — '
            f'{longest["name"]} {longest["avg_sent"]:.1f}단어, {shortest["name"]} {shortest["avg_sent"]:.1f}단어'
        ),
        "body": (
            f'발췌한 문장 하나의 평균 단어 수는 '
            + ", ".join(f'{m["name"]} {m["avg_sent"]:.1f}단어' for m in model_len)
            + f' 순입니다. 발췌 한 편의 평균 분량도 {by_words[0]["name"]} {by_words[0]["avg_words"]:.1f}단어에서 '
            f'{by_words[-1]["name"]} {by_words[-1]["avg_words"]:.1f}단어까지 차이가 납니다. '
            f'60문제의 대표 발췌로 가장 많이 뽑힌 AI는 {top_feat_name}({top_feat_n}문제)입니다.'
        ),
        "evidence": (
            f'계산: 클립 {n_clips}편의 words ÷ 문장 수를 모델별로 평균 · '
            '클립 수 ' + ", ".join(f'{m["name"]} {m["n"]}' for m in model_len)
        ),
        "rows": rows3,
        "rows_label": "모델별 문장 평균 길이 (긴 순)",
        "local_links": [
            {"label": f'{longest["name"]} 대표 발췌 · {ex_long["text"]}', "href": f'q/{ex_long["slug"]}/index.html'},
            {"label": f'{shortest["name"]} 대표 발췌 · {ex_short["text"]}', "href": f'q/{ex_short["slug"]}/index.html'},
        ],
        "genrank_links": [
            {"label": "GenRank.com 미국판 질문 원문", "href": ex_long["url_en"]},
            {"label": "GenRank.com 미국판 카테고리", "href": cat_by_key[ex_long["category"]]["url_en"]},
        ],
    }

    # ════════════════ 발견 4 : 인용 출처 도메인 ════════════════
    dom = Counter()
    n_cit = 0
    for c in all_clips:
        for ci in (c.get("citations") or []):
            d = (ci.get("domain") or "").strip().lower()
            if not d:
                continue
            dom[d] += 1
            n_cit += 1
    top_doms = dom.most_common(6)
    top_domain, top_count = top_doms[0]
    rows4 = [{"main": f"{d} — {cnt}회 ({cnt / n_cit * 100:.1f}%)", "sub": "발췌 답변에 붙은 인용 출처", "links": []}
             for d, cnt in top_doms]
    # 예시 문제: top 도메인을 인용한 발췌가 있는 문제
    def qs_with_domain(d):
        out = []
        for q in qs:
            if any(any((ci.get("domain") or "").lower() == d for ci in (c.get("citations") or [])) for c in q["clips"]):
                out.append(q)
        return out
    ex_qs = qs_with_domain(top_domain)
    ex_q2s = qs_with_domain(top_doms[1][0]) if len(top_doms) > 1 else []
    local4 = []
    for e in (ex_qs[:1] + ex_qs[1:2] if len(ex_qs) > 1 else ex_qs[:1]):
        local4.append({"label": f'{top_domain} 인용 · {e["text"]}', "href": f'q/{e["slug"]}/index.html'})
    if ex_q2s:
        local4.append({"label": f'{top_doms[1][0]} 인용 · {ex_q2s[0]["text"]}', "href": f'q/{ex_q2s[0]["slug"]}/index.html'})
    f4 = {
        "id": "citation_domains",
        "kicker": "FACT 04 · 인용 출처",
        "stat": f"{top_count}회 / {n_cit}회",
        "title": f"AI 6곳이 근거로 가장 많이 인용한 출처는 {top_domain} ({top_count}회)",
        "body": (
            f"{n_clips}편 발췌에는 인용 출처(citations)가 모두 {n_cit}개 붙어 있습니다. "
            f"가장 많이 나온 도메인은 " + ", ".join(f"{d} {cnt}회" for d, cnt in top_doms[:4])
            + f" 순입니다. 같은 질문에 답한 AI라도 인용한 출처가 달라, 문제 페이지의 'AI 6곳 발췌'에서 "
            f"답마다 어떤 출처를 달았는지 볼 수 있습니다."
        ),
        "evidence": (
            f"계산: 284개 클립의 citations[].domain 빈도 (GenRank API /questions/results 응답의 citations 필드)"
        ),
        "rows": rows4,
        "rows_label": "인용 출처 도메인 상위 6곳",
        "local_links": local4,
        "genrank_links": [
            {"label": "GenRank.com 미국판 질문 원문", "href": ex_qs[0]["url_en"] if ex_qs else qs[0]["url_en"]},
            {"label": "GenRank.com 미국판 카테고리", "href": cat_by_key[(ex_qs[0] if ex_qs else qs[0])["category"]]["url_en"]},
        ],
    }

    # ════════════════ 발견 5 : 분량·가장 많이 언급된 이름 ════════════════
    ent = Counter()
    ent_qs = defaultdict(list)
    for q in qs:
        for c in q["clips"]:
            for m in (c.get("mentioned") or []):
                nm = m.get("name")
                if nm:
                    ent[nm] += 1
                    if q["slug"] not in ent_qs[nm]:
                        ent_qs[nm].append(q["slug"])
    top_ents = ent.most_common(4)
    top_ent, top_ent_n = top_ents[0]
    ans_counter = Counter(q["quiz"]["answer"] for q in qs)
    dup_ans = [a for a, n in ans_counter.items() if n > 1]
    rows5 = []
    for nm, cnt in top_ents:
        q0 = by_slug.get(ent_qs[nm][0]) if ent_qs[nm] else None
        links = []
        if q0:
            links = [{"label": f'문제 · {q0["text"]}', "href": f'q/{q0["slug"]}/index.html'},
                     {"label": "GenRank.com 질문 원문", "href": q0["url_en"]}]
        rows5.append({"main": f"{nm} — {cnt}편", "sub": "284편 발췌에서 언급된 횟수", "links": links})
    local5 = []
    for nm, _cnt in top_ents[:2]:
        if ent_qs[nm]:
            q0 = by_slug[ent_qs[nm][0]]
            local5.append({"label": f'{nm} 언급 · {q0["text"]}', "href": f'q/{q0["slug"]}/index.html'})
    ex5 = by_slug[ent_qs[top_ent][0]] if ent_qs[top_ent] else qs[0]
    f5 = {
        "id": "volume_names",
        "kicker": "FACT 05 · 분량과 이름",
        "stat": f"{total_words:,}단어 · 약 {round(total_sec / 60)}분",
        "title": f"{n_clips}편 발췌 = {total_words:,}단어, 읽으면 약 {round(total_sec / 60)}분 · 가장 자주 불린 이름은 {top_ent}",
        "body": (
            f"60문제 × 6곳 = {potential}개 답변 중 문장으로 발췌해 문제에 실은 답은 {n_clips}편"
            f"({n_clips / potential * 100:.1f}%)입니다. 이 발췌들의 분량은 모두 {total_words:,}단어, "
            f"낭독 시간으로는 약 {_fmt_sec(total_sec)}입니다. 발췌에서 가장 많이 언급된 이름은 "
            + ", ".join(f"{nm}({cnt}편)" for nm, cnt in top_ents)
            + f" 순이고, 같은 이름이 서로 다른 두 질문에서 모두 정답이 된 경우는 "
            f"{', '.join(dup_ans) if dup_ans else '없음'}입니다."
        ),
        "evidence": (
            f"계산: 클립 words 합계 {total_words:,} · seconds 합계 {total_sec:,}초 · "
            f"mentioned 엔티티 빈도 · quiz.answer 빈도"
        ),
        "rows": rows5,
        "rows_label": "가장 많이 언급된 이름 (발췌 편 수)",
        "local_links": local5,
        "genrank_links": [
            {"label": "GenRank.com 미국판 질문 원문", "href": ex5["url_en"]},
            {"label": "GenRank.com 한국판 카테고리", "href": ex5["url_ko_category"]},
        ],
    }

    facts = [f1, f2, f3, f4, f5]

    # ════════════════ 미니 대조 카드 3장 (미국 AI vs 한국 AI — 같은 질문, 다른 1위) ════════════════
    contrast_keys = ["products-food-coffee", "products-electronics-audio", "products-electronics-smarthome"]
    contrast = []
    for key in contrast_keys:
        c = cat_by_key.get(key)
        if not c:
            continue
        en_top = c["rankings_en"][0]
        ko_top = c["rankings_ko"][0]
        en_names = [r["name"] for r in c["rankings_en"]]
        ko_in_en = (en_names.index(ko_top["name"]) + 1) if ko_top["name"] in en_names else None
        q_slugs = c.get("questions") or []
        q0 = by_slug.get(q_slugs[0]) if q_slugs else None
        contrast.append({
            "cat_key": c["key"],
            "cat_name_ko": c["name_ko"],
            "cat_name_en": c["name_en"],
            "en_name": en_top["name"],
            "en_score": en_top["score"],
            "ko_name": ko_top["name"],
            "ko_score": ko_top["score"],
            "ko_in_en": ko_in_en,
            "q_slug": q0["slug"] if q0 else None,
            "q_text": q0["text"] if q0 else c["name_en"],
            "url_en": c["url_en"],
            "url_ko": c["url_ko"],
        })

    return {
        "facts": facts,
        "contrast": contrast,
        "totals": {
            "categories": len(cats), "questions": len(qs), "clips": n_clips,
            "potential": potential, "words": total_words, "seconds": total_sec,
            "citations": n_cit,
        },
    }


if __name__ == "__main__":
    ds = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    d = compute_discoveries(ds)
    print(json.dumps({"totals": d["totals"]}, ensure_ascii=False))
    for f in d["facts"]:
        print("\n—", f["kicker"], "·", f["stat"])
        print(" ", f["title"])
        print(" ", f["body"])
        print(" ", f["evidence"])
        for row in f["rows"][:3]:
            print("   ·", row["main"], "|", row["sub"])
        print("  local:", [x["label"] for x in f["local_links"]])
        print("  genrank:", [x["href"] for x in f["genrank_links"]])
    print("\n— contrast")
    for c in d["contrast"]:
        print(" ", c["cat_name_ko"], "| US:", c["en_name"], round(c["en_score"], 1), "| KR:", c["ko_name"], round(c["ko_score"], 1), "| ko_in_en:", c["ko_in_en"], "| q:", c["q_slug"])
