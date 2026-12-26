#!/usr/bin/env python3
"""They said — 스포일러·키 감사 게이트 (GitHub Actions 공용).

pages.yml (배포 전) 과 refresh-data.yml (주간 자동 갱신 후) 이 같은 게이트를 통과해야만
커밋·배포를 진행한다. audit_spoiler.py 가 만든 JSON 을 읽어 항목을 확인하고,
하나라도 실패하면 exit 1.

사용:  python3 scripts/audit_gate.py /tmp/spoiler-audit-ci.json
"""
import json
import sys


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: audit_gate.py <spoiler-audit.json>")
    d = json.loads(open(sys.argv[1], encoding="utf-8").read())
    pg = d.get("predict_game") or {}
    n = d.get("questions_audited", 0)
    checks = {
        "pages == 60": n == 60,
        "featured_leak_pages == 0": d.get("featured_leak_pages", -1) == 0,
        "clips_visible_leak_pages == 0": d.get("clips_visible_leak_pages", -1) == 0,
        "coda_visible_leak_pages == 0": d.get("coda_visible_leak_pages", -1) == 0,
        "clips_spoiler_default_closed == 60": d.get("clips_spoiler_default_closed_pages", -1) == 60,
        "coda_spoiler_default_closed == 60": d.get("coda_spoiler_default_closed_pages", -1) == 60,
        "clips_spoiler_content_preserved == 60": d.get("clips_spoiler_content_preserved_pages", -1) == 60,
        "coda_spoiler_content_preserved == 60": d.get("coda_spoiler_content_preserved_pages", -1) == 60,
        "coda_visible_source_ok == 60": d.get("coda_visible_source_ok_pages", -1) == 60,
        "key_prefix_hits == 0": len(d.get("key_prefix_hits", ["?"])) == 0,
        # v3 — 30초 예측 게임 (누가 1위라 말했을까?)
        "predict_present": bool(pg.get("present")),
        "predict_stages == 6": pg.get("pg_stages", -1) == 6,
        "predict_reveals_default_closed == 6": pg.get("pg_reveals_default_closed", -1) == 6,
        "predict_quiz_answer_leaks == 0": pg.get("quiz_answer_leaks_outside_reveal", -1) == 0,
    }
    for k, v in checks.items():
        print(("OK  " if v else "FAIL"), k)
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
