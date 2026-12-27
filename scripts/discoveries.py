#!/usr/bin/env python3
"""They said — 데이터에서 새로 찾은 사실(발견) 5개를 dataset.json 에서 계산한다. (v3: 대조·예측형)

모든 숫자는 data/they-said/dataset.json 의 실측 캐시에서 그대로 계산한다.
추정·보간·수기 입력 0건. builder(build.py)가 홈 카드와 소개 페이지에 그대로 출력한다.

v3 발견 (v2의 단순 집계 5개 → 미국 vs 한국 대조·역전·착시 5개)
  FACT 01 top1_split            — 미국판 1위와 한국판 1위가 같은 주제 / 한국판 1위가 미국판 5위 안에 드는 주제
  FACT 02 rank_flip             — 똑같은 영문 이름이 한·미에서 몇 계단 뒤집히는가 (미국 5위 → 한국 1위 등)
  FACT 03 model_length          — 모델별 답변 길이 실측 (답변당·문장당 단어)
  FACT 04 only_match            — 미국·한국 AI가 공통으로 1위로 꼽은 유일한 주제 (항공사)
  FACT 05 citation_concentration— 인용 출처 편중 (shopping.google.com 42회는 전부 Google 모델, reddit·youtube는 …)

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


def _pct(a, b):
    return (a / b * 100) if b else 0.0


def compute_discoveries(ds):
    cats = ds["categories"]
    qs = ds["questions"]
    meta = ds.get("meta") or {}
    by_slug = {q["slug"]: q for q in qs}
    cat_by_key = {c["key"]: c for c in cats}
    EN_WEEK = meta.get("en_week", "2026-11-29")
    KO_WEEK = meta.get("ko_week", "2026-12-20")

    # ── 공통: 클립 총계 ──
    all_clips = [c for q in qs for c in q["clips"]]
    n_clips = len(all_clips)
    potential = sum(q["clips_total"] for q in qs)
    total_words = sum(c["words"] for c in all_clips)
    total_sec = sum(c["seconds"] for c in all_clips)
    coda = lambda c: {"label": f'GenRank.com 카테고리 · {c["name_ko"]}',
                      "href": c["url_en"], "href_ko": c["url_ko"]}

    def first_q(c):
        return by_slug.get((c.get("questions") or [None])[0])

    # ════════════════ FACT 01 : 한·미 1위 교체율 ════════════════
    same_top1, diff_top1 = [], []
    ko_top_in_en = []
    for c in cats:
        en_top = c["rankings_en"][0]
        ko_top = c["rankings_ko"][0]
        en_names = [x["name"] for x in c["rankings_en"]]
        if en_top["name"] == ko_top["name"]:
            same_top1.append(c)
        else:
            diff_top1.append(c)
        if ko_top["name"] in en_names:
            ko_top_in_en.append((c, en_names.index(ko_top["name"]) + 1))
        # 2위 일치 여부 (FACT 04 본문용)
    n_cats = len(cats)
    swap_examples = []
    for key in ("products-food-coffee", "products-beauty-skincare", "products-electronics-computers",
                "services-fitness-gyms", "software-lifestyle-translation", "software-entertainment-videostreaming"):
        c = cat_by_key.get(key)
        if not c:
            continue
        swap_examples.append(f'{c["name_ko"]}: 미국판 {c["rankings_en"][0]["name"]} → 한국판 {c["rankings_ko"][0]["name"]}')

    rows1 = []
    for c, en_rank in sorted(ko_top_in_en, key=lambda x: (-(5 - x[1]), x[0]["key"])):
        en_top = c["rankings_en"][0]
        ko_top = c["rankings_ko"][0]
        q0 = first_q(c)
        links = [{"label": f'문제 · {q0["text"]}', "href": f'q/{q0["slug"]}/index.html', "internal": True}] if q0 else []
        links += [{"label": "GenRank 미국판", "href": c["url_en"]},
                  {"label": "GenRank 한국판", "href": c["url_ko"]}]
        rows1.append({
            "main": f'{c["name_ko"]} — 한국판 1위 {ko_top["name"]}이 미국판 {en_rank}위',
            "sub": (f'미국판 1위 {en_top["name"]} (점수 {en_top["score"]:.1f}) · 한국판 1위 {ko_top["name"]} '
                    f'(점수 {ko_top["score"]:.1f})'),
            "links": links,
            "src_url": c["url_en"], "src_url_ko": c["url_ko"], "week": EN_WEEK, "week_ko": KO_WEEK,
        })

    f1 = {
        "id": "top1_split",
        "kicker": "FACT 01 · 한·미 1위 대조",
        "stat": f"{len(diff_top1)} / {n_cats} 주제 1위 교체",
        "title": f"미국판 1위와 한국판 1위가 같은 주제는 {n_cats}개 중 {len(same_top1)}개뿐",
        "body": (
            f"{n_cats}개 주제의 미국판 GenRank.com 1위({EN_WEEK} 회차)와 한국판 1위({KO_WEEK} 주간)를 이름 그대로 맞춰 봤습니다. "
            f"1위가 같은 주제는 {', '.join(c['name_ko'] for c in same_top1) or '없음'} {len(same_top1)}개이고, "
            f"나머지 {len(diff_top1)}개 주제는 1위가 다릅니다. 한국판 1위가 미국판 5위 안에 드는 주제도 "
            f"{len(ko_top_in_en)}개뿐이고, 나머지 {n_cats - len(ko_top_in_en)}개 주제의 한국판 1위는 미국판 5위 밖에 있습니다. "
            f"예 — {swap_examples[0]} · {swap_examples[1]} · {swap_examples[2]}."
        ),
        "evidence": (
            f"계산: dataset.json categories[].rankings_en[0].name vs rankings_ko[0].name 완전 일치 "
            f"{len(same_top1)}/{n_cats} · rankings_ko[0].name ∈ rankings_en[0:5].name "
            f"{len(ko_top_in_en)}/{n_cats} (한글 표기는 다른 이름으로 셈)"
        ),
        "rows": rows1,
        "rows_label": f"한국판 1위가 미국판 5위 안에 든 주제 {len(ko_top_in_en)}개",
        "local_links": (
            [{"label": f'{c["name_ko"]} 카테고리 비교 →', "href": f'c/{c["key"]}/index.html'} for c in diff_top1[:4]]
            + [{"label": f'{c["name_ko"]} 문제 · {first_q(c)["text"]}', "href": f'q/{first_q(c)["slug"]}/index.html'}
               for c in diff_top1[:3] if first_q(c)]
        ),
        "genrank_links": [
            {"label": (f'미국판 · {same_top1[0]["name_ko"]}' if same_top1 else "미국판 카테고리"),
             "href": (same_top1[0]["url_en"] if same_top1 else cats[0]["url_en"])},
            {"label": (f'한국판 · {same_top1[0]["name_ko"]}' if same_top1 else "한국판 카테고리"),
             "href": (same_top1[0]["url_ko"] if same_top1 else cats[0]["url_ko"])},
        ],
    }

    # ════════════════ FACT 02 : 같은 이름의 순위 역전 ════════════════
    overlap = []
    for c in cats:
        en = {x["name"]: x for x in c["rankings_en"]}
        ko = {x["name"]: x for x in c["rankings_ko"]}
        for name in en:
            if name in ko:
                overlap.append({
                    "name": name, "en_rank": en[name]["rank"], "ko_rank": ko[name]["rank"],
                    "en_score": en[name]["score"], "ko_score": ko[name]["score"],
                    "en_url": en[name].get("url"), "ko_url": ko[name].get("url"),
                    "cat_key": c["key"], "cat_name_ko": c["name_ko"], "c": c,
                })
    n_ov = len(overlap)
    up = [o for o in overlap if o["ko_rank"] < o["en_rank"]]
    down = [o for o in overlap if o["ko_rank"] > o["en_rank"]]
    flat = [o for o in overlap if o["ko_rank"] == o["en_rank"]]
    overlap.sort(key=lambda o: (o["ko_rank"] - o["en_rank"], o["ko_rank"], o["name"]))
    up = [o for o in overlap if o["ko_rank"] < o["en_rank"]]
    down = [o for o in overlap if o["ko_rank"] > o["en_rank"]]
    flat = [o for o in overlap if o["ko_rank"] == o["en_rank"]]

    def _delta(o):
        d = o["en_rank"] - o["ko_rank"]
        if d > 0:
            return f"▲{d}계단"
        if d < 0:
            return f"▼{-d}계단"
        return "순위 같음"

    rows2 = []
    for o in overlap:
        c = o["c"]
        q0 = first_q(c)
        links = [{"label": f'문제 · {q0["text"]}', "href": f'q/{q0["slug"]}/index.html', "internal": True}] if q0 else []
        links += [{"label": "GenRank 미국판", "href": c["url_en"]}, {"label": "GenRank 한국판", "href": c["url_ko"]}]
        rows2.append({
            "main": f'{o["name"]} — 미국판 {o["en_rank"]}위 → 한국판 {o["ko_rank"]}위 ({_delta(o)})',
            "sub": f'{o["cat_name_ko"]} · 점수 {o["en_score"]:.1f} → {o["ko_score"]:.1f}',
            "links": links,
            "src_url": c["url_en"], "src_url_ko": c["url_ko"], "week": EN_WEEK, "week_ko": KO_WEEK,
        })
    top_jump = up[0]
    big = [o for o in up if (o["en_rank"] - o["ko_rank"]) >= 2]
    down_txt = " · ".join(f'{o["name"]} {o["en_rank"]}위→{o["ko_rank"]}위' for o in down) or "없음"
    f2 = {
        "id": "rank_flip",
        "kicker": "FACT 02 · 한·미 순위 역전",
        "stat": f"{len(up)} / {n_ov}곳 한국판에서 상승",
        "title": (f'미국에서 {top_jump["en_rank"]}위였던 {top_jump["name"]}가 한국에서는 {top_jump["ko_rank"]}위 — '
                  f'같은 영문 이름 {n_ov}곳 중 {len(up)}곳이 한국판에서 더 높다'),
        "body": (
            f'미국판 1~5위와 한국판 1~3위에 똑같은 영문 이름으로 오른 {n_ov}곳을 나란히 놓았습니다. '
            f'{len(up)}곳은 한국판 순위가 더 높고 {len(down)}곳은 더 낮으며 {len(flat)}곳은 같습니다. '
            f'가장 큰 역전은 {top_jump["cat_name_ko"]} {top_jump["name"]}(미국판 {top_jump["en_rank"]}위 → 한국판 {top_jump["ko_rank"]}위)이고, '
            + (", ".join(f'{o["name"]}({o["en_rank"]}→{o["ko_rank"]}위)' for o in big[1:4]) or "없음")
            + f'가 뒤를 잇습니다. 반대로 내려간 곳은 {down_txt}입니다. '
            f'한국판은 한글 표기가 많아, 같은 브랜드라도 영문 표기가 다르면(예: Netflix ↔ 넷플릭스) 세지 않은 보수적인 수치입니다.'
        ),
        "evidence": (
            f'계산: categories[].rankings_en(1~5위) × rankings_ko(1~3위) 이름 문자열 완전 일치 {n_ov}곳 · '
            f'rank 차이(ko_rank − en_rank) 한국판 상승 {len(up)} · 하락 {len(down)} · 동일 {len(flat)}'
        ),
        "rows": rows2,
        "rows_label": f"이름이 똑같이 겹친 {n_ov}곳 (한국판에서 더 높은 순)",
        "local_links": [{"label": f'{top_jump["cat_name_ko"]} 카테고리 비교 →', "href": f'c/{top_jump["cat_key"]}/index.html'}] + (
            [{"label": f'{top_jump["cat_name_ko"]} 문제 · {first_q(top_jump["c"])["text"]}',
              "href": f'q/{first_q(top_jump["c"])["slug"]}/index.html'}] if first_q(top_jump["c"]) else []
        ),
        "genrank_links": [
            {"label": f'미국판 · {top_jump["cat_name_ko"]}', "href": top_jump["c"]["url_en"]},
            {"label": f'한국판 · {top_jump["cat_name_ko"]}', "href": top_jump["c"]["url_ko"]},
        ],
    }

    # ════════════════ FACT 03 : 모델별 답변 길이 ════════════════
    mstat = defaultdict(list)
    for c in all_clips:
        mstat[c["model_name"]].append(c)
    feat = Counter(q["clips"][q["featured"]]["model_name"] for q in qs)
    model_len = []
    for name, arr in mstat.items():
        model_len.append({
            "name": name, "n": len(arr),
            "avg_words": _avg([c["words"] for c in arr]),
            "avg_sent": _avg([c["words"] / max(1, len(c["sentences"])) for c in arr]),
            "avg_sec": _avg([c["seconds"] for c in arr]),
            "feat": feat.get(name, 0),
        })
    model_len.sort(key=lambda x: -x["avg_words"])
    eligible = [m for m in model_len if m["n"] >= 20] or model_len
    longest_w, shortest_w = eligible[0], eligible[-1]
    by_sent = sorted(eligible, key=lambda x: -x["avg_sent"])
    ratio = longest_w["avg_words"] / shortest_w["avg_words"] if shortest_w["avg_words"] else 0
    sent_ratio = by_sent[0]["avg_sent"] / by_sent[-1]["avg_sent"] if by_sent[-1]["avg_sent"] else 0
    small = [m for m in model_len if m["n"] < 20]
    top_feat_name, top_feat_n = feat.most_common(1)[0]

    def _q_for_model(name):
        return next((q for q in qs if q["clips"][q["featured"]]["model_name"] == name), qs[0])

    ex_long = _q_for_model(longest_w["name"])
    ex_short = _q_for_model(shortest_w["name"])
    rows3 = []
    for m in model_len:
        qm = _q_for_model(m["name"])
        rows3.append({
            "main": f'{m["name"]} — 답변당 {m["avg_words"]:.1f}단어 · 문장당 {m["avg_sent"]:.1f}단어',
            "sub": f'발췌 {m["n"]}편 · 대표 발췌 {m["feat"]}문제 · 한 편 약 {m["avg_sec"]:.0f}초',
            "links": [],
            "src_url": qm["url_en"], "week": EN_WEEK,
        })
    f3 = {
        "id": "model_length",
        "kicker": "FACT 03 · 모델별 답변 길이",
        "stat": f'{longest_w["avg_words"]:.1f} vs {shortest_w["avg_words"]:.1f}단어',
        "title": (f'같은 질문에 답해도 답변 길이가 {ratio:.1f}배 — {longest_w["name"]} {longest_w["avg_words"]:.1f}단어 vs '
                  f'{shortest_w["name"]} {shortest_w["avg_words"]:.1f}단어'),
        "body": (
            f'발췌 한 편(2~4문장)의 평균 단어 수는 '
            + ", ".join(f'{m["name"]} {m["avg_words"]:.1f}단어' for m in model_len)
            + f' 순입니다. 문장 하나로 보면 {by_sent[0]["name"]}가 {by_sent[0]["avg_sent"]:.1f}단어로 가장 길고 '
            f'{by_sent[-1]["name"]}이 {by_sent[-1]["avg_sent"]:.1f}단어로 가장 짧아 {sent_ratio:.1f}배 차이입니다. '
            f'60문제의 대표 발췌로 가장 많이 뽑힌 모델은 {top_feat_name}({top_feat_n}문제)입니다.'
            + (f' 참고로 {", ".join(m["name"] for m in small)}의 발췌는 {", ".join(str(m["n"]) for m in small)}편뿐이라 '
               f'나머지 {len(eligible)}곳과 같은 조건으로 비교하기 어려워 최댓·최솟값에서 뺐습니다.' if small else "")
        ),
        "evidence": (
            f'계산: 클립 {n_clips}편의 words ÷ 발췌 편수(답변당 단어) · words ÷ 문장 수(문장당 단어)를 모델별로 평균 · '
            f'클립 수 ' + ", ".join(f'{m["name"]} {m["n"]}' for m in model_len) + ' · 20편 이상 모델만 최댓·최솟값 비교'
        ),
        "rows": rows3,
        "rows_label": "모델별 답변 길이 (답변당 단어 많은 순)",
        "local_links": [
            {"label": f'{longest_w["name"]} 대표 발췌 · {ex_long["text"]}', "href": f'q/{ex_long["slug"]}/index.html'},
            {"label": f'{shortest_w["name"]} 대표 발췌 · {ex_short["text"]}', "href": f'q/{ex_short["slug"]}/index.html'},
        ],
        "genrank_links": [
            {"label": "질문 원문 · " + ex_long["text"], "href": ex_long["url_en"]},
            {"label": "질문 원문 · " + ex_short["text"], "href": ex_short["url_en"]},
        ],
    }

    # ════════════════ FACT 04 : 유일한 공통 1위 ════════════════
    if same_top1:
        c0 = same_top1[0]
        en_list = c0["rankings_en"]
        ko_list = c0["rankings_ko"]
        second_same = (len(en_list) > 1 and len(ko_list) > 1 and en_list[1]["name"] == ko_list[1]["name"])
        ko_top3_in_en = [x["name"] for x in ko_list if x["name"] in [y["name"] for y in en_list]]
        q0s = [by_slug[s] for s in (c0.get("questions") or []) if s in by_slug]
        rows4 = []
        for x in en_list:
            rows4.append({
                "main": f'미국판 {x["rank"]}위 {x["name"]} — 점수 {x["score"]:.1f}',
                "sub": f'GenRank.com 미국판 {EN_WEEK} 회차 · ' + ("한국판 " + next((f'{k["rank"]}위' for k in ko_list if k["name"] == x["name"]), "3위 밖")),
                "links": ([{"label": "GenRank 엔티티", "href": x["url"]}] if x.get("url") else []),
                "src_url": x.get("url"), "week": EN_WEEK,
            })
        for x in ko_list:
            rows4.append({
                "main": f'한국판 {x["rank"]}위 {x["name"]} — 점수 {x["score"]:.1f}',
                "sub": f'GenRank.com 한국판 {KO_WEEK} 주간 · ' + ("미국판 " + next((f'{e["rank"]}위' for e in en_list if e["name"] == x["name"]), "5위 밖")),
                "links": ([{"label": "GenRank 엔티티", "href": x["url"]}] if x.get("url") else []),
                "src_url": x.get("url"), "week": KO_WEEK,
            })
        f4 = {
            "id": "only_match",
            "kicker": "FACT 04 · 유일한 공통 1위",
            "stat": f"1 / {n_cats} 주제 · {c0['name_ko']}",
            "title": (f"미국 AI와 한국 AI가 1위로 같은 곳을 꼽은 주제는 '{c0['name_ko']}' 하나"
                      + (" — 2위까지 같다" if second_same else "")),
            "body": (
                f"{n_cats}개 주제 가운데 미국판과 한국판의 1위가 같은 주제는 {c0['name_ko']}뿐입니다. "
                f"미국판 1위 {en_list[0]['name']} (점수 {en_list[0]['score']:.1f}) · 한국판 1위 {ko_list[0]['name']} "
                f"(점수 {ko_list[0]['score']:.1f})"
                + (f", 2위도 양쪽 모두 {en_list[1]['name']}" if second_same else "")
                + f"입니다. 한국판 3위 {ko_list[2]['name'] if len(ko_list) > 2 else '-'}는 미국판 5위 안에 없고, "
                f"미국판 3~5위는 " + ", ".join(f'{x["name"]}({x["score"]:.0f})' for x in en_list[2:5]) + "입니다. "
                f"한국판 3위 안에 미국판 5위 안의 이름이 든 곳은 {', '.join(ko_top3_in_en) or '없음'}뿐입니다."
            ),
            "evidence": (
                f"계산: categories[].rankings_en[0].name == rankings_ko[0].name → {len(same_top1)}/{n_cats} "
                f"({', '.join(c['key'] for c in same_top1)}) · 2위 일치 {second_same}"
            ),
            "rows": rows4,
            "rows_label": f"{c0['name_ko']} — 미국판 5위 · 한국판 3위 나란히",
            "local_links": (
                [{"label": f'{c0["name_ko"]} 카테고리 비교 →', "href": f'c/{c0["key"]}/index.html'}]
                + [{"label": f'문제 · {q["text"]}', "href": f'q/{q["slug"]}/index.html'} for q in q0s]
            ),
            "genrank_links": [
                {"label": f'미국판 · {c0["name_ko"]}', "href": c0["url_en"]},
                {"label": f'한국판 · {c0["name_ko"]}', "href": c0["url_ko"]},
            ],
        }
    else:  # 방어: 같은 1위가 하나도 없을 때
        f4 = {
            "id": "only_match", "kicker": "FACT 04 · 유일한 공통 1위", "stat": f"0 / {n_cats} 주제",
            "title": "미국 AI와 한국 AI가 1위로 같은 곳을 꼽은 주제가 없습니다",
            "body": f"{n_cats}개 주제 모두에서 미국판 1위와 한국판 1위가 달랐습니다.",
            "evidence": "계산: categories[].rankings_en[0].name == rankings_ko[0].name → 0", "rows": [],
            "rows_label": "", "local_links": [], "genrank_links": [{"label": "미국판", "href": cats[0]["url_en"]}],
        }

    # ════════════════ FACT 05 : 인용 출처 편중 ════════════════
    dom = Counter()
    dom_models = defaultdict(Counter)
    dom_qs = defaultdict(set)
    n_cit = 0
    model_n = Counter(c["model_name"] for c in all_clips)
    model_dom = defaultdict(set)
    for q in qs:
        for c in q["clips"]:
            for ci in (c.get("citations") or []):
                d = (ci.get("domain") or "").strip().lower()
                if not d:
                    continue
                dom[d] += 1
                dom_models[d][c["model_name"]] += 1
                dom_qs[d].add(q["slug"])
                model_dom[c["model_name"]].add(d)
                n_cit += 1
    top_doms = dom.most_common(6)
    sg_domain, sg_total = top_doms[0]
    sg_by_model = dom_models[sg_domain]
    other_models = [m for m in model_n if sg_by_model.get(m, 0) == 0]
    google_models = [m for m in model_n if sg_by_model.get(m, 0) > 0]
    def _q_for_domain(domain):
        for q in qs:
            for c in q["clips"]:
                if any((ci.get("domain") or "").strip().lower() == domain for ci in (c.get("citations") or [])):
                    return q
        return None

    rows5 = []
    for d, cnt in top_doms:
        who = " · ".join(f"{m} {n}회" for m, n in dom_models[d].most_common(3))
        qd = _q_for_domain(d)
        rows5.append({
            "main": f"{d} — {cnt}회 ({_pct(cnt, n_cit):.1f}%)",
            "sub": f"{len(dom_qs[d])}개 문제에서 인용 · {who}",
            "links": [],
            "src_url": qd["url_en"] if qd else None, "week": EN_WEEK,
        })
    local5 = []
    for d in [sg_domain] + [x[0] for x in top_doms[1:3]]:
        for q in qs:
            hit = next((c for c in q["clips"] if any((ci.get("domain") or "").lower() == d for ci in (c.get("citations") or []))), None)
            if hit:
                local5.append({"label": f'{d} 인용({hit["model_name"]}) · {q["text"]}', "href": f'q/{q["slug"]}/index.html'})
                break
    ex5 = next((q for q in qs if any(c["model_name"] in google_models and any((ci.get("domain") or "").lower() == sg_domain for ci in (c.get("citations") or [])) for c in q["clips"])), qs[0])
    ex5_reddit = next((q for q in qs if q["slug"] != ex5["slug"] and any((ci.get("domain") or "").lower() == "reddit.com" for c in q["clips"] for ci in (c.get("citations") or []))), ex5)
    reddit_cnt = dom.get("reddit.com", 0)
    yt_cnt = dom.get("youtube.com", 0)
    most_div = max(model_n, key=lambda m: len(model_dom[m]))
    least_div = min((m for m in model_n if model_n[m] >= 20), key=lambda m: len(model_dom[m])) if any(model_n[m] >= 20 for m in model_n) else None
    f5 = {
        "id": "citation_concentration",
        "kicker": "FACT 05 · 인용 출처 편중",
        "stat": f"{sg_total}회 전부 {len(google_models)}개 Google 모델",
        "title": (f"AI가 근거로 단 {sg_domain} {sg_total}회는 전부 {'·'.join(google_models)} 몫 — "
                  f"나머지 {len(other_models)}개 모델은 0회"),
        "body": (
            f"발췌 {n_clips}편에 붙은 인용 {n_cit}개 중 {sg_total}개({_pct(sg_total, n_cit):.1f}%)가 {sg_domain}으로 1위였습니다. "
            + ", ".join(f"{m}는 발췌 {model_n[m]}편 중 {sg_by_model.get(m, 0)}편({_pct(sg_by_model.get(m, 0), model_n[m]):.0f}%)" for m in google_models)
            + f"에 이 도메인을 달았고, {', '.join(other_models)} {len(other_models)}개 모델은 0편입니다. "
            f"그다음은 " + ", ".join(f"{d} {cnt}회({len(dom_qs[d])}개 문제)" for d, cnt in top_doms[1:4])
            + f" 순입니다. 인용하는 도메인 수도 모델마다 달라 {most_div}는 발췌 {model_n[most_div]}편에 서로 다른 도메인 {len(model_dom[most_div])}곳, "
            + (f"{least_div}는 {model_n[least_div]}편에 {len(model_dom[least_div])}곳" if least_div else "")
            + "을 씁니다."
        ),
        "evidence": (
            f"계산: 클립 {n_clips}편의 citations[].domain 빈도(총 {n_cit}개)를 모델별로 집계 · "
            f"{sg_domain} {sg_total}회 = " + ", ".join(f"{m} {n}회" for m, n in sg_by_model.most_common())
            + f" · reddit.com {reddit_cnt}회 · youtube.com {yt_cnt}회"
        ),
        "rows": rows5,
        "rows_label": "인용 출처 도메인 상위 6곳 (어느 모델이 달았나)",
        "local_links": (
            local5[:3]
            + [{"label": f'reddit.com 인용 · {ex5_reddit["text"]}', "href": f'q/{ex5_reddit["slug"]}/index.html'}]
        ),
        "genrank_links": [
            {"label": "질문 원문 · " + ex5["text"], "href": ex5["url_en"]},
            {"label": "질문 원문 · " + ex5_reddit["text"], "href": ex5_reddit["url_en"]},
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
        for row in f["rows"][:6]:
            print("   ·", row["main"], "|", row["sub"])
        print("  local:", [x["label"] for x in f["local_links"]])
        print("  genrank:", [x["href"] for x in f["genrank_links"]])
    print("\n— contrast")
    for c in d["contrast"]:
        print(" ", c["cat_name_ko"], "| US:", c["en_name"], round(c["en_score"], 1), "| KR:", c["ko_name"], round(c["ko_score"], 1), "| ko_in_en:", c["ko_in_en"], "| q:", c["q_slug"])
