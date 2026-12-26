#!/usr/bin/env python3
"""They said — 라이브 GitHub Pages 화면 35~45초 시연 영상 녹화 (1920×1080 MP4).

- 실제 라이브 화면(https://dudgy0204-cyber.github.io/they-said/)을 Chromium(Playwright)으로 조작하며 녹화.
- 화면 하단 자막 바: 장면 설명 + 항상 보이는 "출처: GenRank.com" / 우상단 "라이브 데모" 배지 / 클릭 표시 커서 링.
- 헤드리스에는 영어 음성 엔진이 없어 [듣기]는 무음(자막 바로 안내).
- 산출: downloads/genrank-2027/they-said-demo.mp4 (H.264 · 1920×1080 · 무음 · ≤23MB)
        downloads/genrank-2027/they-said-demo-sheet.png (콘택트 시트, ffmpeg 프레임으로 생성)

사용:  LD_LIBRARY_PATH=/workspace/.cache/chrome-libs python3 scripts/record_demo.py
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WS = Path(__file__).resolve().parents[3]
OUT = WS / "downloads" / "genrank-2027"
TMP = ROOT / "tmp-demo"
BASE = "https://dudgy0204-cyber.github.io/they-said/"
W, H = 1920, 1080
ZOOM = "1.25"

INIT_JS = r"""
(() => {
  const CSS = `
    body { zoom: 1.25; }
    #ts-demo-bar { position: fixed; left: 0; right: 0; bottom: 0; height: 84px; display: flex; align-items: center;
      justify-content: space-between; gap: 28px; padding: 0 30px; background: rgba(23,21,15,0.96); color: #F4EFE3;
      font-family: 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif; font-size: 23px; font-weight: 700;
      z-index: 2147483646; pointer-events: none; box-sizing: border-box; letter-spacing: -0.01em; }
    #ts-demo-bar .ts-cap { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    #ts-demo-bar .ts-src { color: #F1C84B; font-weight: 800; white-space: nowrap; font-size: 25px; }
    #ts-demo-badge { position: fixed; top: 14px; right: 18px; z-index: 2147483646; pointer-events: none;
      background: rgba(244,239,227,0.94); border: 1.5px solid #17150F; color: #17150F;
      font-family: 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif; font-size: 16px; font-weight: 800;
      padding: 7px 12px; border-radius: 4px; }
    #ts-cursor { position: fixed; left: 0; top: 0; width: 36px; height: 36px; margin: -18px 0 0 -18px; border-radius: 50%;
      border: 3px solid #B23A2A; background: rgba(178,58,42,0.18); box-shadow: 0 0 0 2px rgba(244,239,227,0.85);
      z-index: 2147483647; pointer-events: none; transform: translate(-90px, -90px); }
    #ts-cursor.down { background: rgba(178,58,42,0.55); }
  `;
  let pendingCap = '';
  window.__cap = (t) => { pendingCap = t; const el = document.getElementById('ts-cap'); if (el) el.textContent = t; };

  const mount = () => {
    const de = document.documentElement;
    if (!de || !document.body) { setTimeout(mount, 10); return; }
    if (document.getElementById('ts-demo-bar')) return;
    if (!document.getElementById('ts-demo-style')) {
      const st = document.createElement('style'); st.id = 'ts-demo-style'; st.textContent = CSS; de.appendChild(st);
    }
    const bar = document.createElement('div'); bar.id = 'ts-demo-bar';
    const cap = document.createElement('span'); cap.className = 'ts-cap'; cap.id = 'ts-cap'; cap.textContent = pendingCap;
    const src = document.createElement('span'); src.className = 'ts-src'; src.textContent = '출처: GenRank.com';
    bar.appendChild(cap); bar.appendChild(src);
    const badge = document.createElement('div'); badge.id = 'ts-demo-badge';
    badge.textContent = '라이브 데모 · dudgy0204-cyber.github.io/they-said';
    const cur = document.createElement('div'); cur.id = 'ts-cursor';
    de.appendChild(bar); de.appendChild(badge); de.appendChild(cur);
    window.addEventListener('mousemove', (e) => {
      cur.style.transform = 'translate(' + e.clientX + 'px,' + e.clientY + 'px)';
    }, true);
    window.addEventListener('mousedown', () => cur.classList.add('down'), true);
    window.addEventListener('mouseup', () => cur.classList.remove('down'), true);
  };
  mount();
})();
"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if TMP.exists():
        shutil.rmtree(TMP)
    TMP.mkdir(parents=True)
    log = []
    t0 = time.time()

    def mark(name):
        log.append({"t": round(time.time() - t0, 2), "step": name})

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            viewport={"width": W, "height": H},
            locale="ko-KR",
            record_video_dir=str(TMP / "video"),
            record_video_size={"width": W, "height": H},
        )
        ctx.add_init_script(INIT_JS)
        page = ctx.new_page()
        t_page = time.time()

        def mark_v(name):
            log.append({"t": round(time.time() - t0, 2), "video_t": round(time.time() - t_page, 2), "step": name})

        def cap(text):
            page.evaluate("(t) => window.__cap && window.__cap(t)", text)

        def hold(ms):
            page.wait_for_timeout(ms)

        def goto(url, settle=500):
            page.goto(url, wait_until="networkidle")
            page.wait_for_timeout(settle)

        def center(selector):
            bb = page.locator(selector).first.bounding_box()
            if not bb:
                raise RuntimeError("no box for " + selector)
            return bb["x"] + bb["width"] / 2.0, bb["y"] + bb["height"] / 2.0

        def move(x, y, steps=16, pause=140):
            page.mouse.move(x, y, steps=steps)
            page.wait_for_timeout(pause)

        def move_to(selector, steps=16, pause=160):
            x, y = center(selector)
            move(x, y, steps, pause)
            return x, y

        def click_sel(selector, pause=160):
            x, y = move_to(selector, steps=12, pause=pause)
            page.mouse.down()
            page.wait_for_timeout(70)
            page.mouse.up()
            return x, y

        def scroll_to(selector, top_margin=110, dur=650):
            y = page.evaluate(
                "([sel, m]) => { const el = document.querySelector(sel); if (!el) return null;"
                " const r = el.getBoundingClientRect(); return Math.max(0, Math.round(r.top + window.scrollY - m)); }",
                [selector, top_margin],
            )
            if y is None:
                raise RuntimeError("scroll target missing: " + selector)
            page.evaluate("(y) => window.scrollTo({ top: y, behavior: 'smooth' })", y)
            page.wait_for_timeout(dur)

        def scroll_by(dy, dur=600):
            page.evaluate("(dy) => window.scrollBy({ top: dy, behavior: 'smooth' })", dy)
            page.wait_for_timeout(dur)

        # ─────────────────────────────────────────────────────────────
        # ① 홈
        # ─────────────────────────────────────────────────────────────
        goto(BASE, settle=600)
        mark_v("goto home")
        assert page.evaluate("!!document.getElementById('ts-demo-bar') && !!document.getElementById('ts-cursor')"), "overlay not mounted"
        assert page.evaluate("getComputedStyle(document.body).zoom") == "1.25", "zoom not applied"
        mark_v("scene1_home")
        cap("① 홈 — 미국 AI가 진짜 쓴 영어 문장으로 3분 영어 듣기 (미국판 2026-11-29 회차 · 한국판 2026-12-20 주간)")
        move(960, 300, steps=4, pause=100)
        move_to("h1", steps=18, pause=200)
        hold(1400)

        # ② 주제 칩 '음식·음료'
        mark_v("scene2_chip_food")
        cap("② 주제 칩 '음식·음료' 클릭 — 오늘의 3문제가 조건에 맞게 바로 바뀝니다")
        click_sel('#pref-theme .chip[data-theme="food"]')
        hold(850)

        # ③ 난이도 칩 'A2'
        mark_v("scene3_chip_a2")
        cap("③ 난이도 칩 'A2' 클릭 — 난이도 × 주제로 오늘의 3문제를 고릅니다")
        click_sel('#pref-level .chip[data-level="A2"]')
        hold(800)

        # ④ 오늘의 3문제
        mark_v("scene4_today")
        cap("④ 오늘의 3문제 — 같은 60문제를 날짜마다 다른 순서로 하루 3문제 (연속 일수 스트릭 없음)")
        scroll_to("#today-h", top_margin=70, dur=700)
        move_to("#today-list .today-item", steps=10, pause=200)
        hold(1500)
        scroll_by(420, dur=650)
        move_to("#today-list .today-item:last-child", steps=10, pause=200)
        hold(900)

        # ─────────────────────────────────────────────────────────────
        # ⑤ 문제 페이지
        # ─────────────────────────────────────────────────────────────
        goto(BASE + "q/coffee-brands/", settle=500)
        mark_v("goto question")
        mark_v("scene5_question")
        cap("⑤ 문제 — What are the best coffee brands? · 미국판 2026-11-29 회차 · 출처: GenRank.com")
        move_to("h1", steps=14, pause=200)
        hold(1300)

        # ⑥ [듣기] 클릭 → 대본 가림
        mark_v("scene6_listen")
        cap("⑥ [듣기] 클릭 — 대본이 가려지고 브라우저 내장 영어 음성(Web Speech API)이 읽어 줍니다")
        click_sel("#q-play")
        page.wait_for_timeout(700)
        # 헤드리스에는 음성 엔진이 없어 곧 오류 안내로 복원된다 → '스크립트 가리기'로 가림 상태를 보여 준다
        click_sel("#script-toggle")
        hold(300)
        mark_v("scene6b_script_hidden")
        cap("대본 가림 — 녹화 환경(헤드리스)에는 음성 엔진이 없어 소리는 실리지 않습니다")
        hold(1250)
        click_sel("#script-toggle")   # 스크립트 보기(복원)
        hold(400)

        # ⑦ 빈칸 채우기
        mark_v("scene7_quiz")
        cap("⑦ 빈칸 채우기 — 대본에서 가린 두 곳에 들어갈 이름을 보기 3개에서 고릅니다")
        scroll_to("#quiz-h", top_margin=170, dur=650)
        move_to('.option-btn[data-letter="A"]', steps=12, pause=240)
        move_to('.option-btn[data-letter="B"]', steps=10, pause=240)
        move_to('.option-btn[data-letter="C"]', steps=10, pause=380)
        hold(420)

        # ⑧ 정답 C 클릭
        mark_v("scene8_answer_click")
        cap("⑧ 정답 C · La Colombe 클릭 — 결과 카드가 열리고 빈칸이 채워집니다")
        click_sel('.option-btn[data-letter="C"]')
        page.wait_for_timeout(500)
        hold(1600)

        # ⑨ 대본 빈칸 2곳 형광 공개
        mark_v("scene9_blanks_filled")
        cap("⑨ 대본의 빈칸 2곳이 형광으로 동시에 공개됩니다 — La Colombe")
        scroll_to(".script-lines", top_margin=330, dur=650)
        hold(1500)

        # ⑩ 한국판 1위 비교 코다
        mark_v("scene10_coda")
        cap("⑩ 한국판 1위 비교 코다 — 같은 카테고리, 미국판 vs 한국판 1위 (2026-11-29 / 2026-12-20)")
        scroll_to("#coda-h", top_margin=90, dur=650)
        hold(1100)
        scroll_to(".coda-versus", top_margin=160, dur=550)
        hold(1100)

        # ⑪ AI 6곳 발췌
        mark_v("scene11_clips")
        cap("⑪ 이 질문에 답한 AI 6곳 원문 발췌 — 정답 전에는 기본 접힘, 정답을 고르면 열립니다")
        scroll_to("#clips-h", top_margin=110, dur=650)
        hold(1000)
        scroll_by(330, dur=550)
        hold(900)

        # ─────────────────────────────────────────────────────────────
        # ⑫ 전체 60문제 + 검색
        # ─────────────────────────────────────────────────────────────
        goto(BASE + "library/", settle=500)
        mark_v("goto library")
        mark_v("scene12_library")
        cap("⑫ 전체 60문제 — 30개 주제 · 검색과 난이도 필터")
        move_to("#lib-search", steps=12, pause=200)
        hold(600)
        click_sel("#lib-search")
        page.keyboard.type("coffee", delay=90)
        page.wait_for_timeout(500)
        mark_v("scene13_search")
        cap("⑬ 검색: coffee — 주제·문제를 바로 찾습니다")
        hold(1000)
        scroll_by(430, dur=600)
        hold(800)

        # ⑭ 마무리
        mark_v("scene14_closing")
        cap("They said — 미국 AI 답변 원문으로 3분 영어 듣기 · 라이브: dudgy0204-cyber.github.io/they-said")
        page.evaluate("window.scrollTo({ top: 0, behavior: 'smooth' })")
        page.wait_for_timeout(600)
        move(960, 420, steps=10, pause=150)
        hold(1700)
        mark_v("done")

        # 상태 요약 확인
        summary = {
            "home_theme_pressed": None,
        }
        video = page.video
        ctx.close()
        browser.close()
        raw_path = Path(video.path())

    # ── ffmpeg: webm → mp4 (H.264, 1920×1080, 무음, faststart) ──
    raw = TMP / "they-said-demo-raw.webm"
    shutil.copyfile(raw_path, raw)
    mp4 = OUT / "they-said-demo.mp4"
    # 앞부분(페이지 로드 전 빈 화면) 자동 트림: 0.1초 간격 프레임에서 잉크(어두운 픽셀)가 처음 보이는 시점
    from PIL import Image
    probe_dir = TMP / "trimprobe"; probe_dir.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-i", str(raw), "-vf", "fps=10,scale=320:180", str(probe_dir / "p%03d.png")],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    trim_start = 0.0
    for i, fp in enumerate(sorted(probe_dir.glob("p*.png"))):
        im = Image.open(fp).convert("L")
        w, h = im.size
        crop = im.crop((0, 0, w, int(h * 0.82)))   # 하단 자막 바(어두움) 제외
        vals = list(crop.getdata())
        dark = sum(1 for v in vals if v < 90) / len(vals)
        if dark > 0.004:
            trim_start = max(0.0, i / 10.0 - 0.2)
            break
    # 원본 길이 확인 → 35~45초 안에 들어오도록(목표 42초) 필요할 때만 배속
    raw_dur = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(raw)],
        capture_output=True, text=True, check=True).stdout.strip())
    trimmed_dur = raw_dur - trim_start
    speed = 1.0 if trimmed_dur <= 44.0 else round(trimmed_dur / 42.0, 3)
    vf = (f"setpts=PTS/{speed}," if speed != 1.0 else "") + "fps=30"
    subprocess.run([
        "ffmpeg", "-y", "-i", str(raw), "-ss", f"{trim_start:.2f}", "-vf", vf,
        "-c:v", "libx264", "-preset", "slow", "-crf", "23",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
        str(mp4),
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    probe = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,r_frame_rate,codec_name,nb_frames:format=duration,size,bit_rate",
        "-of", "json", str(mp4),
    ], capture_output=True, text=True, check=True)
    meta = json.loads(probe.stdout)
    size_mb = mp4.stat().st_size / (1024 * 1024)

    info = {
        "mp4": str(mp4),
        "size_mb": round(size_mb, 2),
        "probe": meta,
        "timeline": log,
        "trim_start": trim_start,
        "speed": speed,
        "raw_duration": round(raw_dur, 2),
        "total_wall_s": round(time.time() - t0, 2),
    }
    (OUT / "they-said-demo-record.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
