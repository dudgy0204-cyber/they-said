/* They said — 클라이언트 동작: Web Speech API 낭독, 오늘의 3문제, 퀴즈, 복습 저장.
   런타임에 외부 API를 부르지 않는다. 데이터는 각 HTML에 인라인 JSON으로 들어 있다. */
(function () {
  'use strict';

  var BASE = document.documentElement.getAttribute('data-base') || './';
  var page = document.body.getAttribute('data-page') || '';
  var KST_MS = 9 * 60 * 60 * 1000;

  /* ── 상태 배너 (v4: 정적 HTML에 문구를 두지 않고, 실제 상황이 생길 때만 JS가 만든다) ── */
  var bannerSpecs = {
    'offline-banner': {
      cls: 'sys-banner', role: 'status',
      html: function () {
        return '<strong>오프라인 상태입니다.</strong> 이 사이트는 각 페이지에 담긴 정적 자료로 계속 동작합니다. '
          + '푼 문제·복습함은 이 기기에만 저장됩니다.';
      }
    },
    'slow-banner': {
      cls: 'sys-banner', role: 'status',
      html: function () {
        return '<span class="spinner" aria-hidden="true"></span><strong>화면을 불러오는 데 평소보다 오래 걸리고 있습니다.</strong> '
          + '잠시만 기다려 주세요. <a class="btn btn-sm" href="">다시 시도</a> '
          + '<a href="' + BASE + 'offline/index.html">자료 상태 안내</a>';
      }
    },
    'error-banner': {
      cls: 'sys-banner is-error', role: 'alert',
      html: function () {
        return '<strong>일부 자료를 불러오지 못했습니다.</strong> '
          + '<a class="btn btn-sm" href="">다시 시도</a> '
          + '<a href="' + BASE + 'offline/index.html">자료 상태 안내</a>';
      }
    }
  };
  function ensureBanner(id) {
    var el = document.getElementById(id);
    if (el) return el;
    var spec = bannerSpecs[id];
    if (!spec) return null;
    el = document.createElement('div');
    el.id = id;
    el.className = spec.cls;
    el.setAttribute('role', spec.role);
    el.innerHTML = spec.html();
    var host = document.getElementById('sys-banners');
    if (host) host.appendChild(el);
    else document.body.insertBefore(el, document.body.firstChild);
    return el;
  }
  function showBanner(id, on) {
    var el = on ? ensureBanner(id) : document.getElementById(id);
    if (el) el.hidden = !on;
  }
  function showDataError(msg) {
    var el = document.getElementById('data-error');
    if (!el) {
      el = document.createElement('div');
      el.className = 'state-card state-error';
      el.id = 'data-error';
      el.innerHTML = '<span class="state-label">STATE · DATA_LOAD_FAILED</span><h3></h3>'
        + '<p>페이지에 담긴 자료를 읽지 못했습니다. 네트워크가 느리거나 파일이 일부만 열린 경우입니다. '
        + '<a href="">다시 시도</a>하거나 <a href="' + BASE + 'offline/index.html">자료 상태 안내</a>를 확인하세요.</p>';
      var main = document.getElementById('main');
      if (main && main.firstChild) main.insertBefore(el, main.firstChild);
      else document.body.insertBefore(el, document.body.firstChild);
    }
    el.hidden = false;
    var h = el.querySelector('h3');
    if (h && msg) h.textContent = msg;
  }
  function showSpeechBanner() {
    var el = document.getElementById('speech-banner');
    if (!el) {
      el = document.createElement('div');
      el.id = 'speech-banner';
      el.className = 'callout';
      el.innerHTML = '<p><strong>이 브라우저는 영어 음성 읽기를 지원하지 않습니다.</strong> 각 문제 페이지의 대본을 읽으며 풀 수 있습니다.</p>';
      var prefs = document.querySelector('.prefs');
      if (prefs && prefs.parentNode) prefs.parentNode.insertBefore(el, prefs);
      else (document.getElementById('main') || document.body).appendChild(el);
    }
    el.hidden = false;
  }
  function initSystemBanners() {
    var update = function () {
      var offline = (typeof navigator.onLine === 'boolean') && !navigator.onLine;
      showBanner('offline-banner', offline);
    };
    window.addEventListener('online', update);
    window.addEventListener('offline', update);
    update();
    /* 4초 안에 준비되지 않으면 그때만 지연 배너를 만든다 */
    setTimeout(function () { if (!window.__tsReady) showBanner('slow-banner', true); }, 4000);
    window.addEventListener('error', function (ev) {
      if (ev && ev.message) showBanner('error-banner', true);
    });
    window.addEventListener('unhandledrejection', function () { showBanner('error-banner', true); });
  }

  /* ── 저장소 (localStorage 불가 시 메모리 폴백) ── */
  var mem = {};
  var store = {
    available: (function () {
      try {
        var k = 'ts:probe';
        window.localStorage.setItem(k, '1');
        window.localStorage.removeItem(k);
        return true;
      } catch (e) { return false; }
    })(),
    get: function (key, fallback) {
      try {
        var raw = this.available ? window.localStorage.getItem(key) : mem[key];
        return raw ? JSON.parse(raw) : fallback;
      } catch (e) { return fallback; }
    },
    set: function (key, value) {
      try {
        var raw = JSON.stringify(value);
        if (this.available) window.localStorage.setItem(key, raw); else mem[key] = raw;
        return true;
      } catch (e) { mem[key] = JSON.stringify(value); return false; }
    }
  };

  /* ── 날짜 (KST) ── */
  function kstDateStr(d) {
    return new Date((d ? d.getTime() : Date.now()) + KST_MS).toISOString().slice(0, 10);
  }
  function kstDateLabel(dateStr) {
    var parts = dateStr.split('-').map(Number);
    var dt = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
    var days = ['일', '월', '화', '수', '목', '금', '토'];
    return parts[0] + '년 ' + parts[1] + '월 ' + parts[2] + '일 ' + days[dt.getUTCDay()] + '요일';
  }

  /* ── 결정적 난수 (날짜별로 같은 3문제) ── */
  function hashStr(s) {
    var h = 2166136261;
    for (var i = 0; i < s.length; i++) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }
  function mulberry32(a) {
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function seededShuffle(arr, seed) {
    var out = arr.slice();
    var rnd = mulberry32(seed);
    for (var i = out.length - 1; i > 0; i--) {
      var j = Math.floor(rnd() * (i + 1));
      var t = out[i]; out[i] = out[j]; out[j] = t;
    }
    return out;
  }

  /* ── 음성 낭독 ── */
  var speech = {
    supported: typeof window.speechSynthesis !== 'undefined' && typeof window.SpeechSynthesisUtterance !== 'undefined',
    synth: window.speechSynthesis || null,
    voice: null,
    session: 0,
    pickVoice: function () {
      if (!this.synth) return null;
      var voices = this.synth.getVoices() || [];
      var en = voices.filter(function (v) { return /^en([-_]|$)/i.test(v.lang || ''); });
      if (!en.length) return null;
      var prefer = ['Google US English', 'Samantha', 'Microsoft Aria', 'Microsoft Zira', 'Microsoft Jenny', 'Alex', 'Daniel'];
      for (var i = 0; i < prefer.length; i++) {
        for (var j = 0; j < en.length; j++) {
          if ((en[j].name || '').indexOf(prefer[i]) !== -1) return en[j];
        }
      }
      for (var k = 0; k < en.length; k++) if (/^en[-_]US$/i.test(en[k].lang || '')) return en[k];
      return en[0];
    },
    init: function () {
      if (!this.supported) return;
      var self = this;
      this.voice = this.pickVoice();
      try {
        this.synth.addEventListener('voiceschanged', function () { self.voice = self.pickVoice(); });
      } catch (e) { /* 구형 브라우저 */ }
    },
    stop: function () {
      this.session++;
      if (this.synth) { try { this.synth.cancel(); } catch (e) {} }
    },
    /* sentences 를 차례로 낭독. opts: {rate, onSentence(i), onEnd, onError, onWaiting, onSlow} */
    speak: function (sentences, opts) {
      opts = opts || {};
      var self = this;
      if (!this.supported) { if (opts.onError) opts.onError('unsupported'); return; }
      this.stop();
      var token = this.session;
      var rate = opts.rate || 1.0;
      var list = (sentences || []).filter(function (s) { return s && s.length; });
      if (!list.length) { if (opts.onEnd) opts.onEnd(); return; }
      var idx = 0;
      var started = false;
      var slowTimer = null;
      var waitTimer = null;
      var startNext = function () {
        if (token !== self.session) return;
        if (idx >= list.length) { if (opts.onEnd) opts.onEnd(); return; }
        var i = idx++;
        var u = new window.SpeechSynthesisUtterance(list[i]);
        u.lang = 'en-US';
        u.rate = rate;
        u.pitch = 1;
        if (self.voice) u.voice = self.voice;
        u.onstart = function () {
          if (token !== self.session) return;
          started = true;
          if (slowTimer) { clearTimeout(slowTimer); slowTimer = null; }
          if (opts.onSentence) opts.onSentence(i);
        };
        u.onend = function () { if (token === self.session) startNext(); };
        u.onerror = function (ev) {
          if (token !== self.session) return;
          var err = (ev && ev.error) || '';
          if (err === 'interrupted' || err === 'canceled') return;
          if (slowTimer) { clearTimeout(slowTimer); slowTimer = null; }
          if (opts.onError) opts.onError(err || 'speech-error');
        };
        try { self.synth.speak(u); } catch (e) { if (opts.onError) opts.onError('speech-exception'); }
      };
      var begin = function () {
        if (token !== self.session) return;
        /* 첫 문장이 3.5초 안에 시작되지 않으면 '음성 지연' 안내 */
        slowTimer = setTimeout(function () {
          if (token === self.session && !started && opts.onSlow) opts.onSlow();
        }, 3500);
        /* Chrome: cancel 직후 바로 speak 하면 무시되는 경우가 있어 아주 짧게 늦춘다 */
        setTimeout(startNext, 60);
      };
      var voices = [];
      try { voices = this.synth.getVoices() || []; } catch (e) { voices = []; }
      if (!this.voice && voices.length) this.voice = this.pickVoice();
      if (!this.voice && !voices.length) {
        /* 음성 목록이 아직 로드되지 않음 — 로딩 중 안내 후 최대 2.5초 기다렸다가 시도 */
        if (opts.onWaiting) opts.onWaiting();
        var proceeded = false;
        var onVoices = function () {
          if (proceeded) return;
          proceeded = true;
          if (waitTimer) { clearTimeout(waitTimer); waitTimer = null; }
          self.voice = self.pickVoice();
          begin();
        };
        try { this.synth.addEventListener('voiceschanged', onVoices); } catch (e) { /* 구형 브라우저 */ }
        waitTimer = setTimeout(onVoices, 2500);
      } else {
        begin();
      }
    }
  };
  speech.init();

  function readJSON(id) {
    var el = document.getElementById(id);
    if (!el) return null;
    try { return JSON.parse(el.textContent); } catch (e) { return null; }
  }

  function setPressed(group, attr, value) {
    if (!group) return;
    var btns = group.querySelectorAll('[data-' + attr + ']');
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute('aria-pressed', btns[i].getAttribute('data-' + attr) === value ? 'true' : 'false');
    }
  }

  function fmtSeconds(sec) {
    var s = Math.max(0, Math.round(sec || 0));
    return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2);
  }

  function copyText(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(legacyCopy(text)); });
    } else {
      done(legacyCopy(text));
    }
  }
  function legacyCopy(text) {
    try {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.left = '-9999px';
      document.body.appendChild(ta); ta.select();
      var ok = document.execCommand('copy');
      document.body.removeChild(ta);
      return ok;
    } catch (e) { return false; }
  }

  /* ── 틀린 문장 · 복습함(북마크) ── */
  function getWrong() { return store.get('ts:wrong', []) || []; }
  function addWrong(item) {
    var list = getWrong().filter(function (w) { return w.slug !== item.slug; });
    list.unshift(item);
    store.set('ts:wrong', list.slice(0, 30));
  }
  function getSaved() { return store.get('ts:saved', []) || []; }
  function isSaved(slug) {
    return getSaved().some(function (s) { return s.slug === slug; });
  }
  function toggleSaved(item) {
    var list = getSaved();
    var has = list.some(function (s) { return s.slug === item.slug; });
    if (has) {
      list = list.filter(function (s) { return s.slug !== item.slug; });
    } else {
      list.unshift(item);
    }
    store.set('ts:saved', list.slice(0, 60));
    return !has;
  }
  function getReviewItems() {
    /* 복습함 = 저장(북마크) + 틀린 문제, 같은 문제는 한 번만 */
    var seen = {}, out = [];
    getSaved().forEach(function (s) {
      if (s && s.slug && !seen[s.slug]) { seen[s.slug] = 1; out.push({ kind: 'saved', d: s }); }
    });
    getWrong().forEach(function (w) {
      if (w && w.slug && !seen[w.slug]) { seen[w.slug] = 1; out.push({ kind: 'wrong', d: w }); }
    });
    return out;
  }
  function getSolved() {
    var day = store.get('ts:solved', {});
    return (day && day[kstDateStr()]) || [];
  }
  function markSolved(slug) {
    var date = kstDateStr();
    var all = store.get('ts:solved', {}) || {};
    var arr = all[date] || [];
    if (arr.indexOf(slug) === -1) arr.push(slug);
    all[date] = arr;
    /* 최근 14일만 보관 */
    var keys = Object.keys(all).sort();
    if (keys.length > 14) { delete all[keys[0]]; }
    store.set('ts:solved', all);
    return arr;
  }

  /* ═════════════════ 홈 ═════════════════ */
  function initHome() {
    var index = readJSON('ts-index');
    var clips = readJSON('ts-clips');
    if (!index || !clips) {
      showDataError('문제 목록을 불러오지 못했습니다');
      index = index || [];
      clips = clips || {};
    }
    var listEl = document.getElementById('today-list');
    var dateEl = document.getElementById('today-date');
    var statusEl = document.getElementById('home-status');
    var progressEl = document.getElementById('today-progress');
    var completeEl = document.getElementById('today-complete');
    var mainBtn = document.getElementById('today-play-all');
    var mainBtnLabel = document.getElementById('today-play-all-label');
    var nextBtn = document.getElementById('today-next-set');
    var copyBtn = document.getElementById('today-copy');
    var reviewEl = document.getElementById('review-list');
    var reviewCopyBtn = document.getElementById('review-copy');

    if (!speech.supported) showSpeechBanner();

    var prefs = store.get('ts:prefs', { level: 'all', theme: 'all' }) || { level: 'all', theme: 'all' };
    var today = [];
    var playingAll = false;

    function setIndexKey(date) {
      return 'ts:set:' + date + ':' + prefs.level + ':' + prefs.theme;
    }
    function pickToday(date) {
      var pool = index.filter(function (q) {
        return (prefs.level === 'all' || q.level === prefs.level) && (prefs.theme === 'all' || q.theme === prefs.theme);
      });
      if (!pool.length) pool = index.slice();
      var shuffled = seededShuffle(pool, hashStr(date + '|' + prefs.level + '|' + prefs.theme));
      var setIdx = store.get(setIndexKey(date), 0) || 0;
      var out = [];
      var totalSets = Math.max(1, Math.floor(shuffled.length / 3));
      setIdx = ((setIdx % totalSets) + totalSets) % totalSets;
      for (var i = 0; i < Math.min(3, shuffled.length); i++) {
        out.push(shuffled[(setIdx * 3 + i) % shuffled.length]);
      }
      return { items: out, setIdx: setIdx, totalSets: totalSets };
    }

    function playClipFor(slug, onDone) {
      var c = clips[slug];
      if (!c) { if (onDone) onDone(); return; }
      var rate = store.get('ts:rate', 1.0) || 1.0;
      speech.speak(c.s, {
        rate: rate,
        onSentence: function (i, total) { statusEl.textContent = '듣는 중 · ' + (i + 1) + ' / ' + c.s.length + '문장'; },
        onEnd: function () { if (onDone) onDone(); },
        onError: function () {
          statusEl.textContent = '이 브라우저에서는 영어 음성을 재생하지 못했습니다. 스크립트를 읽어 보세요.';
          statusEl.classList.add('is-error');
          if (onDone) onDone();
        }
      });
    }

    function stopAll() {
      playingAll = false;
      speech.stop();
      if (mainBtn) { mainBtn.setAttribute('aria-pressed', 'false'); if (mainBtnLabel) mainBtnLabel.textContent = '오늘의 3문제 이어 듣기'; }
      var btns = listEl.querySelectorAll('.js-play');
      for (var i = 0; i < btns.length; i++) { btns[i].setAttribute('aria-pressed', 'false'); btns[i].querySelector('.js-play-label').textContent = '듣기'; }
    }

    function playAllFrom(i) {
      if (!playingAll) return;
      if (i >= today.length) {
        playingAll = false;
        if (mainBtn) { mainBtn.setAttribute('aria-pressed', 'false'); if (mainBtnLabel) mainBtnLabel.textContent = '오늘의 3문제 다시 듣기'; }
        statusEl.textContent = '세 문제를 다 들었습니다. 문제를 눌러 답을 골라 보세요.';
        return;
      }
      statusEl.textContent = '오늘의 ' + (i + 1) + ' / ' + today.length + '번째 문제';
      playClipFor(today[i].slug, function () { playAllFrom(i + 1); });
    }

    function grVisible(url) {
      return String(url || '').replace('https://www.', '').replace('http://www.', '').replace('https://', '');
    }

    function render() {
      var date = kstDateStr();
      var picked = pickToday(date);
      today = picked.items;
      if (dateEl) dateEl.textContent = kstDateLabel(date);
      if (!listEl) return;
      var solved = getSolved();
      var html = '';
      for (var i = 0; i < today.length; i++) {
        var q = today[i];
        var isDone = solved.indexOf(q.slug) !== -1;
        var cite = q.url_en
          ? ' · <cite class="gr-cite" data-genrank-source="' + escapeHTML(q.url_en) + '"><a href="' + escapeHTML(q.url_en) + '" target="_blank" rel="noopener">' + escapeHTML(grVisible(q.url_en)) + '</a></cite> · <span class="gr-week">측정 주 ' + escapeHTML(q.week) + ' 회차</span>'
          : '';
        html += '<li class="today-item' + (isDone ? ' is-done' : '') + '" data-slug="' + q.slug + '"' + (q.url_en ? ' data-genrank-source="' + escapeHTML(q.url_en) + '"' : '') + '>' +
          '<div class="q-no">문제 ' + (i + 1) + ' / ' + today.length + '</div>' +
          '<div class="q-text">' + escapeHTML(q.text) + '</div>' +
          '<div class="q-meta">' + escapeHTML(q.cat_ko) + ' · ' + escapeHTML(q.theme_ko) + ' · <span class="tag level">' + q.level + '</span> · 약 ' + fmtSeconds(q.seconds) + ' · 미국판 ' + q.week + ' 회차' + cite + '</div>' +
          '<div class="today-actions">' +
          '<button class="btn js-play" type="button" data-slug="' + q.slug + '" aria-pressed="false">' +
          '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2 1l9 5-9 5z"/></svg><span class="js-play-label">듣기</span></button>' +
          '<a class="btn" href="' + escapeHTML(q.url) + '">문제 풀기 →</a>' +
          '</div></li>';
      }
      listEl.innerHTML = html;

      /* 진행 상황 */
      var doneCount = today.filter(function (q) { return solved.indexOf(q.slug) !== -1; }).length;
      if (progressEl) progressEl.textContent = '오늘 3문제 중 ' + doneCount + '문제 완료';
      if (completeEl) completeEl.hidden = !(today.length > 0 && doneCount === today.length);
      if (nextBtn) nextBtn.hidden = !(today.length > 0 && doneCount === today.length);
      if (mainBtnLabel) mainBtnLabel.textContent = doneCount > 0 && doneCount < today.length ? '오늘의 3문제 이어 듣기 (' + doneCount + '/3 완료)' : '오늘의 3문제 듣기';
      updateReviewCount();

      /* 칩 상태 */
      setPressed(document.getElementById('pref-level'), 'level', prefs.level);
      setPressed(document.getElementById('pref-theme'), 'theme', prefs.theme);
    }

    function escapeHTML(s) {
      return String(s).replace(/[&<>"']/g, function (c) {
        return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
      });
    }

    /* 이벤트 */
    document.addEventListener('click', function (ev) {
      var t = ev.target;
      var chip = t.closest ? t.closest('[data-level],[data-theme]') : null;
      if (chip) {
        if (chip.hasAttribute('data-level')) prefs.level = chip.getAttribute('data-level');
        if (chip.hasAttribute('data-theme')) prefs.theme = chip.getAttribute('data-theme');
        store.set('ts:prefs', prefs);
        stopAll();
        render();
        statusEl.textContent = '조건에 맞는 3문제를 다시 골랐습니다.';
        return;
      }
      var playBtn = t.closest ? t.closest('.js-play') : null;
      if (playBtn && listEl.contains(playBtn)) {
        ev.preventDefault();
        var slug = playBtn.getAttribute('data-slug');
        var wasOn = playBtn.getAttribute('aria-pressed') === 'true';
        stopAll();
        if (!wasOn) {
          playBtn.setAttribute('aria-pressed', 'true');
          playBtn.querySelector('.js-play-label').textContent = '멈춤';
          playClipFor(slug, function () {
            playBtn.setAttribute('aria-pressed', 'false');
            playBtn.querySelector('.js-play-label').textContent = '다시 듣기';
            statusEl.textContent = '다 들었습니다. [문제 풀기]로 답을 고르세요.';
          });
        } else {
          statusEl.textContent = '멈췄습니다.';
        }
        return;
      }
      if (t.closest && t.closest('#today-play-all')) {
        if (playingAll) { stopAll(); statusEl.textContent = '멈췄습니다.'; return; }
        if (!speech.supported) { statusEl.textContent = '이 브라우저에서는 영어 음성을 재생하지 못했습니다. 스크립트를 읽어 보세요.'; return; }
        playingAll = true;
        mainBtn.setAttribute('aria-pressed', 'true');
        if (mainBtnLabel) mainBtnLabel.textContent = '멈춤';
        playAllFrom(0);
        return;
      }
      if (t.closest && t.closest('#today-next-set')) {
        stopAll();
        var date = kstDateStr();
        var cur = store.get(setIndexKey(date), 0) || 0;
        store.set(setIndexKey(date), cur + 1);
        render();
        statusEl.textContent = '다음 3문제를 열었습니다.';
        var first = listEl.querySelector('.btn');
        if (first) first.focus();
        return;
      }
      if (t.closest && t.closest('#today-copy')) {
        var date2 = kstDateStr();
        var solved = getSolved();
        var lines = ['[They said] ' + kstDateLabel(date2) + ' · 미국 AI 답변 원문으로 3분 영어 듣기', ''];
        for (var i = 0; i < today.length; i++) {
          var q = today[i];
          var mark = solved.indexOf(q.slug) !== -1 ? '완료' : '남음';
          lines.push((i + 1) + '. ' + q.text + ' (' + q.level + ', ' + mark + ')');
          lines.push('   ' + absoluteUrl(q.url));
        }
        lines.push('', '2026년 12월 에디션 (2026-11-29 회차) · 출처: GenRank.com');
        copyText(lines.join('\n'), function (ok) {
          statusEl.textContent = ok ? '오늘의 3문제를 복사했습니다.' : '복사에 실패했습니다.';
        });
        return;
      }
      if (t.closest && t.closest('#review-copy')) {
        var items = getReviewItems();
        if (!items.length) { statusEl.textContent = '복습함에 담긴 문제가 아직 없습니다.'; return; }
        var out = ['[They said 복습함] 저장·틀린 문제 ' + items.length + '개', ''];
        for (var k = 0; k < items.length; k++) {
          var w = items[k].d;
          out.push((k + 1) + '. ' + (items[k].kind === 'saved' ? '[저장] ' : '[틀림] ') + w.text);
          if (w.sentence) out.push('   "' + w.sentence + '"');
          out.push('   ' + absoluteUrl(w.url));
        }
        out.push('', '출처: GenRank.com · 2026년 12월 에디션 (2026-11-29 회차)');
        copyText(out.join('\n'), function (ok) {
          statusEl.textContent = ok ? '복습함 ' + items.length + '개를 복사했습니다.' : '복사에 실패했습니다.';
        });
        return;
      }
    });

    function absoluteUrl(u) {
      try { return new URL(u, window.location.href).href; } catch (e) { return u; }
    }

    function updateReviewCount() {
      var c = document.getElementById('cta-review-count');
      if (c) c.textContent = String(getReviewItems().length);
    }

    function renderReview() {
      if (!reviewEl) return;
      var items = getReviewItems();
      updateReviewCount();
      if (!items.length) {
        reviewEl.innerHTML = '<li class="clip-row"><p class="clip-empty">틀린 문장과 저장한 문제가 아직 없습니다. 문제를 풀고 틀리거나 \'복습함에 담기\'를 누르면 여기에 담깁니다.</p></li>';
        if (reviewCopyBtn) reviewCopyBtn.disabled = true;
        return;
      }
      if (reviewCopyBtn) reviewCopyBtn.disabled = false;
      var html = '';
      for (var i = 0; i < Math.min(items.length, 10); i++) {
        var it = items[i];
        var w = it.d;
        html += '<li class="clip-row">' +
          '<div class="clip-model"><a href="' + escapeHTML(w.url) + '">' + escapeHTML(w.text) + '</a> ' +
          '<span class="tag">' + (it.kind === 'saved' ? '저장' : '틀림') + '</span></div>' +
          (w.sentence ? '<p class="clip-quote">' + escapeHTML(w.sentence) + '</p>' : '') +
          '<div class="clip-source"><span>정답: ' + escapeHTML(w.answer || '') + '</span><span>' + escapeHTML(w.date || '') + '</span></div>' +
          '</li>';
      }
      reviewEl.innerHTML = html;
    }

    render();
    renderReview();
    /* 다른 탭에서 푼 문제가 있으면 홈으로 돌아왔을 때 다시 그린다 */
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden && !playingAll) { render(); renderReview(); }
    });
  }

  /* ═════════════════ 문제 페이지 ═════════════════ */
  function initQuestion() {
    var data = readJSON('q-data');
    if (!data || !data.question || !data.clips) { showDataError('문제 자료를 불러오지 못했습니다'); return; }
    var q = data.question;
    var clips = data.clips;
    var featured = clips[q.featured];
    if (!featured || !featured.sentences) { showDataError('발췌 자료를 불러오지 못했습니다'); return; }
    var scriptEl = document.getElementById('script');
    var playBtn = document.getElementById('q-play');
    var playLabel = document.getElementById('q-play-label');
    var statusEl = document.getElementById('q-status');
    var resultEl = document.getElementById('quiz-result');
    var optionsEl = document.getElementById('quiz-options');
    var toggleBtn = document.getElementById('script-toggle');
    var rateBtns = document.querySelectorAll('.speed-btn[data-rate]');
    var answered = false;
    var rate = store.get('ts:rate', 1.0) || 1.0;

    function setRate(r) {
      rate = r;
      store.set('ts:rate', r);
      for (var i = 0; i < rateBtns.length; i++) {
        rateBtns[i].setAttribute('aria-pressed', String(parseFloat(rateBtns[i].getAttribute('data-rate')) === r));
      }
    }
    setRate(rate);

    function setStatus(msg, isError) {
      if (!statusEl) return;
      statusEl.textContent = msg || '';
      if (isError) statusEl.classList.add('is-error'); else statusEl.classList.remove('is-error');
    }
    function setHidden(hidden) {
      if (!scriptEl) return;
      if (hidden) scriptEl.classList.add('is-hidden'); else scriptEl.classList.remove('is-hidden');
      if (toggleBtn) toggleBtn.textContent = hidden ? '스크립트 보기' : '스크립트 가리기';
      if (toggleBtn) toggleBtn.setAttribute('aria-expanded', String(!hidden));
    }

    function playFeatured() {
      if (!speech.supported) { setStatus('이 브라우저에서는 영어 음성을 재생하지 못했습니다. 스크립트를 읽어 보세요.', true); return; }
      setHidden(true);
      playBtn.setAttribute('aria-pressed', 'true');
      playLabel.textContent = '듣는 중';
      setStatus('듣는 중… (' + fmtSeconds(featured.seconds) + ')');
      var lines = scriptEl ? scriptEl.querySelectorAll('.script-line') : [];
      speech.speak(featured.sentences, {
        rate: rate,
        onWaiting: function () { setStatus('음성 목록을 불러오는 중… 잠시만 기다려 주세요. (네트워크가 느리면 몇 초 걸릴 수 있습니다)'); },
        onSlow: function () {
          if (answered) return;
          setHidden(false);
          setStatus('음성이 늦게 응답하고 있습니다. 대본을 보며 풀거나 [듣기]를 다시 눌러 보세요. (스크립트를 열었습니다)', true);
        },
        onSentence: function (i) {
          for (var k = 0; k < lines.length; k++) lines[k].classList.toggle('is-active', k === i);
          setStatus('듣는 중 · ' + (i + 1) + ' / ' + featured.sentences.length + '문장');
        },
        onEnd: function () {
          playBtn.setAttribute('aria-pressed', 'false');
          playLabel.textContent = '다시 듣기';
          for (var k = 0; k < lines.length; k++) lines[k].classList.remove('is-active');
          if (!answered) {
            setStatus('다 들었습니다. 보기에서 답을 고르세요. [스크립트 보기]를 누르면 대본을 볼 수 있습니다.');
            var firstOpt = optionsEl ? optionsEl.querySelector('.option-btn') : null;
            if (firstOpt) firstOpt.focus();
          } else {
            setStatus('다 들었습니다.');
          }
        },
        onError: function () {
          playBtn.setAttribute('aria-pressed', 'false');
          playLabel.textContent = '듣기';
          setStatus('이 브라우저에서 영어 음성을 재생하지 못했습니다(음성 엔진 없음·차단). 스크립트를 읽어 보세요.', true);
          setHidden(false);
        }
      });
    }

    function stopAudio() {
      speech.stop();
      if (playBtn) { playBtn.setAttribute('aria-pressed', 'false'); playLabel.textContent = '듣기'; }
      var clipBtns = document.querySelectorAll('.clip-play');
      for (var i = 0; i < clipBtns.length; i++) clipBtns[i].setAttribute('aria-pressed', 'false');
      var lines = scriptEl ? scriptEl.querySelectorAll('.script-line') : [];
      for (var k = 0; k < lines.length; k++) lines[k].classList.remove('is-active');
    }

    function revealAnswer(chosenLetter) {
      answered = true;
      var correct = q.quiz.correct_letter;
      var isRight = chosenLetter === correct;
      /* 빈칸 채우기 — 주 빈칸(#script-blank)과 추가 빈칸(.blank-extra)을 모두 동시에 형광 공개 */
      var blanks = scriptEl ? scriptEl.querySelectorAll('.blank') : [];
      for (var bi = 0; bi < blanks.length; bi++) {
        var bel = blanks[bi];
        if (bel.textContent.toLowerCase() !== String(q.quiz.answer).toLowerCase()) bel.textContent = q.quiz.answer;
        bel.classList.add('filled');
      }
      if (scriptEl) {
        scriptEl.classList.add('revealed');
      }
      /* 하단 스포일러 상자(AI 6곳 발췌 · 코다): 정답 공개 시 둘 다 자동으로 열고 안내 문구를 바꾼다 */
      var spoilerEl = document.getElementById('clips-spoiler');
      if (spoilerEl) {
        var spoilerSummary = spoilerEl.querySelector('summary');
        if (spoilerSummary) spoilerSummary.textContent = 'AI 6곳 답변 나란히 비교 (정답 공개됨)';
        spoilerEl.open = true;
      }
      var resultReview = document.getElementById('result-review');
      if (resultReview) resultReview.hidden = isRight;
      var codaEl = document.getElementById('coda-spoiler');
      if (codaEl) {
        var codaSummary = codaEl.querySelector('summary');
        if (codaSummary) codaSummary.textContent = '미국판 vs 한국판 1위 비교 (정답 공개됨)';
        codaEl.open = true;
      }
      setHidden(false);
      /* 보기 표시 */
      var btns = optionsEl.querySelectorAll('.option-btn');
      for (var i = 0; i < btns.length; i++) {
        var b = btns[i];
        b.disabled = true;
        if (b.getAttribute('data-letter') === correct) b.classList.add('is-correct');
        if (b.getAttribute('data-letter') === chosenLetter && !isRight) b.classList.add('is-wrong');
        b.setAttribute('aria-pressed', String(b.getAttribute('data-letter') === chosenLetter));
      }
      if (resultEl) {
        resultEl.hidden = false;
        resultEl.classList.toggle('is-wrong', !isRight);
        var stamp = resultEl.querySelector('.result-stamp');
        var body = resultEl.querySelector('.result-body');
        if (stamp) stamp.textContent = isRight ? '정답' : '아쉽습니다';
        if (body) {
          body.textContent = isRight
            ? '이 발췌에서 가장 먼저 나온 이름은 ' + q.quiz.answer + '입니다. 아래 정답 문장을 다시 들어 보세요.'
            : '정답은 ' + correct + '. ' + q.quiz.answer + '입니다. 이 문장을 복습 목록에 담았습니다.';
        }
      }
      var solved = markSolved(q.slug);
      var sentence = featured.sentences[data.answerLine] || featured.sentences[0];
      if (!isRight) {
        addWrong({ slug: q.slug, text: q.text, sentence: sentence, answer: q.quiz.answer, url: data.url || '', date: data.weekLabel || '' });
      }
      setStatus(isRight ? '정답입니다. 아래에서 뜻과 한국판 1위를 이어 보세요.' : '틀렸습니다. 복습 목록에 담았습니다.');
      var naEl = document.getElementById('next-actions');
      if (naEl) {
        naEl.hidden = false;
        unlockNextActions();
        syncBookmarkBtn();
      }
      var resultPlay = document.getElementById('result-play');
      if (resultPlay) {
        resultPlay.onclick = function () {
          if (!speech.supported) { setStatus('이 브라우저에서는 영어 음성을 재생하지 못했습니다.', true); return; }
          speech.speak([sentence], {
            rate: rate,
            onSentence: function () { var l = scriptEl.querySelector('.script-line.is-answer'); if (l) l.classList.add('is-active'); },
            onEnd: function () { var l = scriptEl.querySelector('.script-line.is-answer'); if (l) l.classList.remove('is-active'); }
          });
        };
      }
    }

    /* ── 바로 해 보기 (정답 확인 후 다음 행동) ── */
    var naBookmark = document.getElementById('na-bookmark');
    var naCompare = document.getElementById('na-compare');
    var naCopy = document.getElementById('na-copy-card');
    var naStatus = document.getElementById('na-copy-status');
    var answerSentence = featured.sentences[data.answerLine] || featured.sentences[0] || '';
    var savedItem = {
      slug: q.slug, text: q.text, sentence: answerSentence, answer: q.quiz.answer,
      url: data.url || '', date: data.weekLabel || ''
    };
    function syncBookmarkBtn() {
      if (!naBookmark) return;
      var on = isSaved(q.slug);
      naBookmark.setAttribute('aria-pressed', String(on));
      naBookmark.textContent = on ? '복습함에 담았습니다 ✓ (누르면 빼기)' : '이 문제 복습함에 담기';
      if (on) naBookmark.classList.remove('btn-primary'); else naBookmark.classList.add('btn-primary');
    }
    if (naBookmark) naBookmark.addEventListener('click', function () {
      var added = toggleSaved(savedItem);
      syncBookmarkBtn();
      if (naStatus) naStatus.textContent = added
        ? '복습함에 담았습니다. 홈의 복습함(#review-h)이나 전체 60문제의 복습함 필터에서 다시 볼 수 있습니다.'
        : '복습함에서 뺐습니다.';
    });
    if (naCompare) naCompare.addEventListener('click', function () {
      var codaEl = document.getElementById('coda-spoiler');
      if (codaEl) codaEl.open = true;
      var codaHead = document.getElementById('coda-h');
      if (codaHead && codaHead.scrollIntoView) codaHead.scrollIntoView({ behavior: 'smooth', block: 'start' });
      if (codaEl && codaEl.querySelector('summary')) codaEl.querySelector('summary').focus();
      if (naStatus) naStatus.textContent = '한국판 1위 비교 코다를 펼쳤습니다. 아래에서 미국판·한국판 순위를 나란히 보세요.';
    });
    if (naCopy) naCopy.addEventListener('click', function () {
      var gloss = (featured.glossary || []).map(function (g) { return g.term + ' — ' + g.meaning; });
      var lines = [
        '[They said 표현 카드] ' + q.text,
        '정답: ' + q.quiz.answer,
        '“' + answerSentence + '”',
        gloss.length ? '표현: ' + gloss.join(' / ') : '',
        '발췌: ' + featured.model_name + ' (' + featured.provider + ') · 약 ' + fmtSeconds(featured.seconds),
        '측정 주: 미국판 2026-11-29 회차 (12월 월간 에디션) · 한국판 2026-12-20 주간',
        '출처: GenRank.com ' + (q.url_en || '')
      ].filter(function (x) { return x; });
      copyText(lines.join('\n'), function (ok) {
        if (naStatus) naStatus.textContent = ok
          ? '표현 카드를 복사했습니다. 메모·채팅에 붙여 넣어 보세요.'
          : '복사에 실패했습니다. 대본을 길게 눌러 직접 복사해 주세요.';
      });
    });
    syncBookmarkBtn();

    /* 정답 전에는 '바로 해 보기'가 미리보기(잠금) 상태 — 정답을 고르면 바로 켜진다 */
    function unlockNextActions() {
      var na = document.getElementById('next-actions');
      if (!na || na.getAttribute('data-locked') === 'false') return;
      na.setAttribute('data-locked', 'false');
      var lockNote = document.getElementById('na-lock');
      if (lockNote) lockNote.hidden = true;
      var ctl = na.querySelectorAll('[aria-disabled="true"]');
      for (var ui = 0; ui < ctl.length; ui++) ctl[ui].setAttribute('aria-disabled', 'false');
    }
    (function lockNextActions() {
      var na = document.getElementById('next-actions');
      if (!na) return;
      na.addEventListener('click', function (ev) {
        if (na.getAttribute('data-locked') !== 'true') return;
        ev.preventDefault();
        ev.stopPropagation();
        if (naStatus) naStatus.textContent = '아직 잠겨 있습니다. 빈칸 보기에서 정답을 고르면 이 버튼이 바로 켜집니다.';
      }, true);
    })();

    if (playBtn) playBtn.addEventListener('click', function () {
      if (playBtn.getAttribute('aria-pressed') === 'true') { stopAudio(); setStatus('멈췄습니다.'); }
      else playFeatured();
    });
    for (var i = 0; i < rateBtns.length; i++) {
      rateBtns[i].addEventListener('click', function () {
        var r = parseFloat(this.getAttribute('data-rate'));
        setRate(r);
        setStatus('속도를 ' + r.toFixed(1) + '×로 바꿨습니다. 듣기를 다시 누르면 적용됩니다.');
      });
    }
    if (toggleBtn) toggleBtn.addEventListener('click', function () {
      var nowHidden = scriptEl.classList.contains('is-hidden');
      setHidden(!nowHidden);
      if (!nowHidden) setStatus('스크립트를 가렸습니다.');
    });
    if (optionsEl) optionsEl.addEventListener('click', function (ev) {
      var btn = ev.target.closest ? ev.target.closest('.option-btn') : null;
      if (!btn || answered || btn.disabled) return;
      stopAudio();
      revealAnswer(btn.getAttribute('data-letter'));
    });
    var clipBtns = document.querySelectorAll('.clip-play');
    for (var c = 0; c < clipBtns.length; c++) {
      (function (btn) {
        btn.addEventListener('click', function () {
          var idx = parseInt(btn.getAttribute('data-clip'), 10);
          var clip = clips[idx];
          if (!clip) return;
          if (btn.getAttribute('aria-pressed') === 'true') { stopAudio(); setStatus('멈췄습니다.'); return; }
          stopAudio();
          if (!speech.supported) { setStatus('이 브라우저에서는 영어 음성을 재생하지 못했습니다. 스크립트를 읽어 보세요.', true); return; }
          btn.setAttribute('aria-pressed', 'true');
          setStatus('다른 답 발췌를 듣는 중… (' + clip.model_name + ')');
          speech.speak(clip.sentences, {
            rate: rate,
            onWaiting: function () { setStatus('음성 목록을 불러오는 중… (' + clip.model_name + ')'); },
            onSlow: function () { setStatus('음성이 늦게 응답하고 있습니다. 스크립트를 보며 들어 보세요.', true); },
            onEnd: function () { btn.setAttribute('aria-pressed', 'false'); setStatus('다 들었습니다.'); },
            onError: function () { btn.setAttribute('aria-pressed', 'false'); setStatus('이 브라우저에서 영어 음성을 재생하지 못했습니다. 스크립트를 읽어 보세요.', true); }
          });
        });
      })(clipBtns[c]);
    }
    if (!speech.supported) showSpeechBanner();
    /* 자바스크립트가 켜져 있으면 '정답 보기(no-JS)' 상자는 접어 둔다 */
    var nojsBoxes = document.querySelectorAll('.nojs-answer');
    for (var n = 0; n < nojsBoxes.length; n++) nojsBoxes[n].hidden = true;
    setHidden(false);
  }

  /* ═════════════════ 전체 문제(검색·난이도·복습함 필터) ═════════════════ */
  function initLibrary() {
    var input = document.getElementById('lib-search');
    var countEl = document.getElementById('lib-count');
    var blocks = document.querySelectorAll('#lib-list .cat-block');
    var emptyEl = document.getElementById('lib-empty');
    var resetBtn = document.getElementById('lib-reset');
    if (!input) return;

    function ensureEmpty() {
      emptyEl = document.getElementById('lib-empty');
      if (emptyEl) { resetBtn = document.getElementById('lib-reset'); return; }
      emptyEl = document.createElement('div');
      emptyEl.className = 'state-card state-empty';
      emptyEl.id = 'lib-empty';
      emptyEl.innerHTML = '<span class="state-label">STATE · EMPTY_RESULT</span>'
        + '<h3>이 조건에 맞는 문제가 없습니다</h3>'
        + '<p>검색어·난이도·복습함 필터를 함께 고르면 맞는 문제가 없을 수 있습니다. <strong>[필터 초기화]</strong>로 전체 60문제를 다시 보거나 다른 검색어를 넣어 보세요.</p>'
        + '<div class="btn-row"><button class="btn btn-red" id="lib-reset" type="button">필터 초기화</button><a class="btn btn-quiet" href="' + BASE + 'index.html">오늘의 3문제로</a></div>';
      var list = document.getElementById('lib-list');
      if (list && list.parentNode) list.parentNode.insertBefore(emptyEl, list.nextSibling);
      else (document.getElementById('main') || document.body).appendChild(emptyEl);
      resetBtn = document.getElementById('lib-reset');
      if (resetBtn) resetBtn.addEventListener('click', function () { resetFilters(); });
    }
    var level = 'all';
    var savedOnly = false;
    var levelBtns = document.querySelectorAll('.lib-level[data-level]');
    var savedBtn = document.querySelector('.lib-saved');

    function savedMap() {
      var m = {};
      getSaved().forEach(function (s) { if (s && s.slug) m[s.slug] = 1; });
      return m;
    }

    function apply() {
      var q = (input.value || '').trim().toLowerCase();
      var saved = savedMap();
      var shown = 0;
      for (var b = 0; b < blocks.length; b++) {
        var items = blocks[b].querySelectorAll('.q-item');
        var visibleInBlock = 0;
        for (var i = 0; i < items.length; i++) {
          var it = items[i];
          var hay = (it.getAttribute('data-search') || '').toLowerCase();
          var lv = it.getAttribute('data-level') || '';
          var slug = it.getAttribute('data-slug') || '';
          var ok = (level === 'all' || lv === level) && (!q || hay.indexOf(q) !== -1) && (!savedOnly || !!saved[slug]);
          it.hidden = !ok;
          if (ok) { visibleInBlock++; shown++; }
        }
        blocks[b].hidden = visibleInBlock === 0;
      }
      if (countEl) countEl.textContent = '60문제 중 ' + shown + '문제';
      if (shown === 0) {
        ensureEmpty();
        emptyEl.hidden = false;
      } else if (emptyEl) {
        emptyEl.hidden = true;
      }
    }

    function setLevel(lv) {
      level = lv;
      for (var k = 0; k < levelBtns.length; k++) levelBtns[k].setAttribute('aria-pressed', String(levelBtns[k].getAttribute('data-level') === level));
    }
    function setSavedOnly(on) {
      savedOnly = !!on;
      if (savedBtn) savedBtn.setAttribute('aria-pressed', String(savedOnly));
    }
    function resetFilters() {
      input.value = '';
      setLevel('all');
      setSavedOnly(false);
      apply();
      input.focus();
    }

    input.addEventListener('input', apply);
    for (var i = 0; i < levelBtns.length; i++) {
      levelBtns[i].addEventListener('click', function () {
        setLevel(this.getAttribute('data-level'));
        apply();
      });
    }
    if (savedBtn) savedBtn.addEventListener('click', function () {
      setSavedOnly(!savedOnly);
      apply();
    });
    if (resetBtn) resetBtn.addEventListener('click', resetFilters);

    /* URL 파라미터: ?level=A2 · ?saved=1 · ?q=coffee (문제 페이지 '바로 해 보기'에서 이어짐) */
    try {
      var params = new URLSearchParams(window.location.search);
      var lvParam = (params.get('level') || '').toUpperCase();
      if (lvParam === 'A2' || lvParam === 'B1') setLevel(lvParam);
      if (params.get('saved') === '1') setSavedOnly(true);
      var qp = params.get('q');
      if (qp) input.value = qp;
    } catch (e) { /* 구형 브라우저는 파라미터를 무시 */ }
    apply();
  }

  /* ═════════════════ 자료 상태 안내(오프라인 데모) ═════════════════ */
  function initStates() {
    var demo = document.getElementById('state-demo');
    if (!demo) return;
    var log = document.getElementById('state-log');
    var tries = 0;
    var retry = document.getElementById('state-retry');
    if (retry) retry.addEventListener('click', function () {
      tries++;
      retry.disabled = true;
      retry.innerHTML = '<span class="spinner" aria-hidden="true"></span> 다시 시도하는 중…';
      if (log) log.textContent = '요청을 다시 보내는 중… (응답이 느린 상태를 가정한 화면입니다)';
      setTimeout(function () {
        retry.disabled = false;
        retry.innerHTML = '다시 시도';
        if (log) log.textContent = tries >= 3
          ? '세 번 다시 시도했지만 응답이 없습니다. 잠시 후 다시 열거나 [에디션 안내]에서 마지막 회차 정보를 확인하세요.'
          : '여전히 응답이 없습니다. 느린 연결에서는 몇 초가 걸릴 수 있습니다.';
      }, 1400);
    });
  }

  /* ═════════════════ 30초 예측 게임 (누가 1위라 말했을까?) ═════════════════ */
  function initPredict() {
    var main = document.getElementById('main');
    if (!main) return;
    var stages = main.querySelectorAll('.pg-stage');
    var scoreEl = document.getElementById('pg-score');
    var finalEl = document.getElementById('pg-final');
    var completeEl = document.getElementById('pg-complete');
    var total = stages.length;
    var correct = 0, done = 0;

    function updateScore() {
      var txt = '맞힌 예측 ' + correct + ' / ' + total;
      if (scoreEl) scoreEl.textContent = done === total ? txt + ' — 게임 끝!' : txt + ' · 남은 예측 ' + (total - done);
      if (finalEl) finalEl.textContent = txt;
      if (completeEl) completeEl.hidden = !(total > 0 && done === total);
    }

    for (var s = 0; s < stages.length; s++) {
      (function (stage) {
        var answer = stage.getAttribute('data-answer') || '';
        var opts = stage.querySelectorAll('.pg-opt');
        var status = stage.querySelector('.pg-status');
        var reveal = stage.querySelector('.pg-reveal');
        var summary = reveal ? reveal.querySelector('summary') : null;
        for (var i = 0; i < opts.length; i++) {
          opts[i].addEventListener('click', function () {
            if (stage.getAttribute('data-done') === 'true') return;
            stage.setAttribute('data-done', 'true');
            var picked = (this.querySelector('.pg-opt-text') || this).textContent.trim();
            var right = picked === answer;
            for (var k = 0; k < opts.length; k++) {
              opts[k].disabled = true;
              var nm = (opts[k].querySelector('.pg-opt-text') || opts[k]).textContent.trim();
              if (nm === answer) opts[k].classList.add('is-correct');
            }
            if (!right) this.classList.add('is-wrong');
            this.setAttribute('aria-pressed', 'true');
            if (reveal) reveal.open = true;
            if (summary) summary.textContent = summary.textContent.replace('(예측 후 열기)', '(정답 공개됨)');
            if (status) {
              status.textContent = right ? '정답입니다! ' + answer : '아쉽습니다 — 정답은 ' + answer;
              status.classList.toggle('is-wrong', !right);
            }
            done++;
            if (right) correct++;
            updateScore();
          });
        }
      })(stages[s]);
    }
    updateScore();
  }

  initSystemBanners();
  try {
    if (page === 'home') initHome();
    if (page === 'question') initQuestion();
    if (page === 'library') initLibrary();
    if (page === 'predict') initPredict();
    if (page === 'states') initStates();
  } catch (err) {
    showBanner('error-banner', true);
    if (window.console && console.error) console.error(err);
  }
  window.__tsReady = true;
  showBanner('slow-banner', false);

  /* 페이지 이동 시 낭독 정지 */
  window.addEventListener('pagehide', function () { speech.stop(); });
})();
