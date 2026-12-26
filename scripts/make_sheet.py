#!/usr/bin/env python3
"""they-said-demo.mp4 → 콘택트 시트 PNG (3×4, 각 컷 타임스탬프·장면 라벨).

장면 시각은 they-said-demo-record.json 의 timeline(video_t - trim_start)에서 가져온다.
사용: python3 scripts/make_sheet.py
"""
import json
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WS = Path("/workspace")
OUT = WS / "downloads" / "genrank-2027"
FONT = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"

COLS, ROWS = 3, 4
TW, TH = 640, 360
PAD = 10
LABEL_H = 38
TOP = 78

SCENES = [
    ("scene1_home", 0.75, "① 홈 — 미국 AI 답변 원문으로 3분 영어 듣기"),
    ("scene2_chip_food", 0.95, "② 주제 칩 '음식·음료' 클릭"),
    ("scene3_chip_a2", 0.60, "③ 난이도 칩 'A2' 클릭"),
    ("scene4_today", 1.25, "④ 오늘의 3문제 (매일 다른 3문제 · 스트릭 없음)"),
    ("scene5_question", 0.85, "⑤ 문제 페이지 — What are the best coffee brands?"),
    ("scene6b_script_hidden", 0.45, "⑥ [듣기] 클릭 → 대본 가림(블러)"),
    ("scene7_quiz", 1.35, "⑦ 빈칸 채우기 — 보기 3개"),
    ("scene8_answer_click", 1.15, "⑧ 정답 C (La Colombe) 클릭 → 결과 카드"),
    ("scene9_blanks_filled", 1.30, "⑨ 대본 빈칸 2곳 형광 공개"),
    ("scene10_coda", 2.10, "⑩ 한국판 1위 비교 코다"),
    ("scene11_clips", 1.45, "⑪ AI 6곳 원문 발췌 (정답 후 열림)"),
    ("scene13_search", 1.00, "⑫ 전체 60문제 · 검색 'coffee'"),
]


def main():
    mp4 = OUT / "they-said-demo.mp4"
    sheet = OUT / "they-said-demo-sheet.png"
    rec = json.loads((OUT / "they-said-demo-record.json").read_text(encoding="utf-8"))
    dur = float(rec["probe"]["format"]["duration"])
    trim = float(rec.get("trim_start", 0.0))
    speed = float(rec.get("speed", 1.0))
    marks = {x["step"]: max(0.0, (x["video_t"] - trim) / speed) for x in rec.get("timeline", []) if "video_t" in x}

    t = []
    for step, off, _label in SCENES:
        t.append(max(0.05, min(dur - 0.05, marks.get(step, dur * 0.5) + off)))

    font = ImageFont.truetype(FONT, 20)
    font_small = ImageFont.truetype(FONT, 17)
    title_font = ImageFont.truetype(FONT, 30)

    W = COLS * TW + (COLS + 1) * PAD
    H = TOP + ROWS * (TH + LABEL_H + PAD) + PAD
    img = Image.new("RGB", (W, H), (244, 239, 227))
    d = ImageDraw.Draw(img)
    d.text((PAD, 16), "They said — 라이브 시연 영상 콘택트 시트 (1920×1080 · H.264 · 무음)", font=title_font, fill=(23, 21, 15))
    d.text((PAD, 52), "https://dudgy0204-cyber.github.io/they-said/ · 출처: GenRank.com · 미국판 2026-11-29 회차 / 한국판 2026-12-20 주간", font=font_small, fill=(75, 70, 58))

    tmp = OUT / "_sheet_tmp"
    tmp.mkdir(exist_ok=True)
    for i, ((_step, _off, label), tt) in enumerate(zip(SCENES, t)):
        fp = tmp / f"f{i:02d}.png"
        subprocess.run(["ffmpeg", "-y", "-ss", f"{tt:.2f}", "-i", str(mp4), "-frames:v", "1", "-vf", f"scale={TW}:{TH}", str(fp)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        frame = Image.open(fp).convert("RGB")
        r, c = divmod(i, COLS)
        x = PAD + c * (TW + PAD)
        y = TOP + r * (TH + LABEL_H + PAD)
        img.paste(frame, (x, y))
        mm, ss = divmod(int(tt), 60)
        d.rectangle([x, y + TH, x + TW, y + TH + LABEL_H], fill=(23, 21, 15))
        d.text((x + 10, y + TH + 7), f"{mm:02d}:{ss:02d}  {label}", font=font, fill=(244, 239, 227))
    img.save(sheet, "PNG", optimize=True)
    print("sheet:", sheet, img.size, "times:", [round(x, 1) for x in t])


if __name__ == "__main__":
    main()
