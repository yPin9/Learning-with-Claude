/* 互動教材共用動畫引擎。不用 module，直接用 file:// 開也能跑。

   Lesson.anim(root, { h, code, steps })
     h      舞台高度；寬度固定 560
     code   左側程式碼（字串）
     steps  [{ line, say, move, hold, nodes }]
              line   目前執行到第幾行（1 起，可省略）
              say    旁白（HTML）
              move   這一步的移動時間 ms（預設 1000）
              hold   移動完停留多久 ms（預設依旁白長度）
              nodes  這一步結束時舞台上的東西
   每一步只描述「結束時的畫面」，引擎用 k 對應前後兩步的同一個東西，自動補間。

   節點：
     box(k, x, y, w, h, 文字, 選項)   文字置中的方塊
     arr(k, x1, y1, x2, y2, 選項)     箭頭，選項 b 是彎曲量
   選項： c    class，見 lesson.css「舞台上的東西」
         from [x, y] 新出現時從哪裡飛過來（不給就原地淡入）
         d    0 到 0.8，延遲這一步的多少比例才開始動 */
(function () {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const el = (tag, cls, html) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    return e;
  };
  const NS = 'http://www.w3.org/2000/svg';
  const sv = (tag, attrs) => {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  };
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const still = matchMedia('(prefers-reduced-motion:reduce)');

  /* ---- 程式碼 ---- */
  const KW = /^(?:int|char|const|unsigned|void|return|static|for|if|else|sizeof|size_t|uint16_t|uint32_t|while|struct)$/;
  const hl = line => line.replace(/\/\*.*?\*\/|"(?:\\.|[^"\\])*"|[A-Za-z_]\w*|[<>&]/g, t =>
    t.startsWith('/*') ? `<span class="tk-c">${esc(t)}</span>` : KW.test(t) ? `<span class="tk-k">${t}</span>` : esc(t));
  function sheet(text) {
    const pre = el('pre', 'sheet', text.split('\n').map(l => `<span class="ln">${hl(l)}</span>`).join(''));
    pre.tabIndex = 0;
    return pre;
  }

  /* ---- 節點 ---- */
  const box = (k, x, y, w, h, t = '', o = {}) => ({ k, x, y, w, h, t: String(t), ...o });
  const arr = (k, x1, y1, x2, y2, o = {}) => ({ k, arrow: true, x1, y1, x2, y2, b: 0, ...o });
  const lerp = (a, b, f) => a + (b - a) * f;
  const ease = f => f < .5 ? 4 * f * f * f : 1 - Math.pow(-2 * f + 2, 3) / 2;

  function make(n) {
    const g = sv('g', {});
    g.append(...(n.arrow ? [sv('path', { pathLength: 1 }), sv('polygon', {})] : [sv('rect', { rx: 3 }), sv('text', {})]));
    return g;
  }
  function paint(g, a, b, f0) {
    const n = b || a, d = n.d || 0, f = ease(Math.max(0, Math.min(1, (f0 - d) / (1 - d))));
    const src = f < .5 && a ? a : n;
    g.setAttribute('class', (n.arrow ? 'arr ' : '') + (src.c || ''));
    let o = b ? (a ? 1 : b.from ? Math.min(1, f * 6) : f) : 1 - f;
    if (n.arrow) {
      const s = a && b ? a : n, v = q => lerp(s[q], n[q], f);
      const x1 = v('x1'), y1 = v('y1'), x2 = v('x2'), y2 = v('y2'), k = v('b');
      const len = Math.hypot(x2 - x1, y2 - y1) || 1;
      const cx = (x1 + x2) / 2 + (y2 - y1) / len * k, cy = (y1 + y2) / 2 - (x2 - x1) / len * k;
      const al = Math.hypot(x2 - cx, y2 - cy) || 1, ux = (x2 - cx) / al, uy = (y2 - cy) / al;
      const bx = x2 - ux * 13, by = y2 - uy * 13, grow = a ? 1 : f;
      g.firstChild.setAttribute('d', `M${x1} ${y1}Q${cx} ${cy} ${bx} ${by}`);
      g.firstChild.setAttribute('stroke-dasharray', `${grow} 2`);
      g.lastChild.setAttribute('points', `${x2},${y2} ${bx - uy * 7},${by + ux * 7} ${bx + uy * 7},${by - ux * 7}`);
      g.lastChild.setAttribute('opacity', grow > .95 ? 1 : 0);
      if (b) o = 1;
    } else {
      const s = a && b ? a : b && b.from ? { ...b, x: b.from[0], y: b.from[1] } : n, v = q => lerp(s[q], n[q], f);
      const x = v('x'), y = v('y'), w = v('w'), h = v('h'), r = g.firstChild, t = g.lastChild;
      r.setAttribute('x', x); r.setAttribute('y', y); r.setAttribute('width', w); r.setAttribute('height', h);
      t.setAttribute('x', /\bleft\b/.test(n.c) ? x + (/\bframe\b/.test(n.c) ? 12 : 0) : x + w / 2);
      t.setAttribute('y', y + (n.top ? n.top : h / 2));
      if (t.textContent !== src.t) t.textContent = src.t;
    }
    g.setAttribute('opacity', o);
  }

  /* ---- 播放器 ---- */
  const players = [];
  let active = null;
  function auto() {
    if (active || still.matches) return;
    const p = players.find(q => q.seen && !q.touched && q.root.isConnected);
    if (p) p.play();
  }
  const io = new IntersectionObserver(es => {
    es.forEach(e => {
      const p = players.find(q => q.svg === e.target);
      if (!p) return;
      p.seen = e.intersectionRatio >= .7;
      if (!e.isIntersecting) p.pause();
    });
    auto();
  }, { threshold: [0, .7] });

  function anim(root, { h, code, steps }) {
    const wrap = el('div', 'anim'), pre = sheet(code), svg = sv('svg', { viewBox: `0 0 560 ${h}`, 'aria-hidden': 'true' });
    const say = el('p', 'say'), ctl = el('div', 'ctl');
    const bPlay = el('button', 'btn main', '播放'), bPrev = el('button', 'btn', '上一步'), bNext = el('button', 'btn', '下一步');
    const bSpeed = el('button', 'btn', '速度 1×'), step = el('span', 'step');
    let t0 = 0;
    const T = steps.map(s => {
      const chars = s.say.replace(/<[^>]*>/g, '').length, move = s.move ?? 1000, hold = s.hold ?? Math.max(1300, chars * 105);
      const o = { start: t0, moved: t0 + move, end: t0 + move + hold };
      t0 = o.end;
      return o;
    });
    const total = t0;
    ctl.append(bPlay, bPrev, bNext, bSpeed, step);
    wrap.append(pre, svg, say, ctl);
    root.append(wrap);
    const lines = $$('.ln', pre);

    let t = T[0].moved, cur = -1, els = [], raf = 0, last = 0, stop = total, speed = 1;
    const at = () => { const i = T.findIndex(s => t < s.end); return i < 0 ? T.length - 1 : i; };
    function draw() {
      const i = at();
      if (i !== cur) {
        cur = i;
        const A = i ? steps[i - 1].nodes : [], B = steps[i].nodes;
        const am = new Map(A.map(n => [n.k, n])), bk = new Set(B.map(n => n.k));
        els = [...A.filter(n => !bk.has(n.k)).map(n => [make(n), n, null]), ...B.map(n => [make(n), am.get(n.k), n])];
        svg.replaceChildren(...els.map(e => e[0]));
        lines.forEach((l, n) => l.classList.toggle('now', n + 1 === steps[i].line));
        say.innerHTML = steps[i].say;
      }
      const f = still.matches ? 1 : Math.min(1, (t - T[i].start) / (T[i].moved - T[i].start || 1));
      els.forEach(([g, a, b]) => paint(g, a, b, f));
      step.textContent = `${i + 1} / ${steps.length}`;
      step.setAttribute('aria-label', `第 ${i + 1} 步，共 ${steps.length} 步`);
      bPrev.disabled = i === 0;
      bNext.disabled = i === steps.length - 1;
      bPlay.textContent = raf ? '暫停' : t >= total ? '重播' : '播放';
    }
    const me = { root: wrap, svg, seen: false, touched: false, T, seek, play, pause };
    function tick(now) {
      t = Math.min(stop, t + Math.min(60, now - last) * speed);
      last = now;
      if (t >= stop) { raf = 0; if (active === me) active = null; draw(); if (stop === total) auto(); return; }
      raf = requestAnimationFrame(tick);
      draw();
    }
    function run(until) {
      if (active && active !== me) active.pause();
      active = me; me.touched = true; stop = until; last = performance.now();
      cancelAnimationFrame(raf); raf = requestAnimationFrame(tick); draw();
    }
    function play() { say.removeAttribute('aria-live'); if (t >= total) t = 0; run(total); }
    function pause() { if (!raf) return; cancelAnimationFrame(raf); raf = 0; if (active === me) active = null; draw(); }
    function seek(v) { me.touched = true; pause(); t = v; draw(); }
    bPlay.onclick = () => raf ? pause() : play();
    bNext.onclick = () => { say.setAttribute('aria-live', 'polite'); const i = at() + 1; t = T[i].start; run(T[i].moved); };
    bPrev.onclick = () => { say.setAttribute('aria-live', 'polite'); seek(T[at() - 1].moved); };
    bSpeed.onclick = () => { speed = { 1: 1.5, 1.5: .5, .5: 1 }[speed]; bSpeed.textContent = `速度 ${speed}×`; };
    players.push(me); io.observe(svg); draw();
    return me;
  }

  /* ---- 分頁：同一塊舞台換不同動畫 items = [[標籤, () => 動畫設定], ...] ---- */
  function tabs(root, items) {
    const row = el('div', 'row tabs'), hold = el('div');
    let now;
    const btns = items.map(([label, get]) => {
      const b = el('button', 'btn', esc(label));
      b.onclick = () => { show(b, get); if (!still.matches) now.play(); };
      row.append(b);
      return b;
    });
    function show(b, get) {
      if (now) { now.pause(); io.unobserve(now.svg); players.splice(players.indexOf(now), 1); }
      btns.forEach(x => x.setAttribute('aria-pressed', String(x === b)));
      hold.replaceChildren();
      now = anim(hold, get());
    }
    root.append(row, hold);
    show(btns[0], items[0][1]);
  }

  /* ---- 側欄與深淺色 ---- */
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch { /* 只影響本次瀏覽 */ } },
  };
  const html = document.documentElement;
  html.dataset.theme = store.get('lesson-theme') || (matchMedia('(prefers-color-scheme:dark)').matches ? 'dark' : 'light');
  (function side() {
    const secs = $$('main section[data-title]'), nav = el('nav'), foot = el('div', 'foot'), theme = el('button');
    nav.setAttribute('aria-label', '本章目錄');
    nav.innerHTML = '<ol>' + secs.map(s => `<li><a href="#${s.id}">${esc(s.dataset.title)}</a></li>`).join('') + '</ol>';
    const label = () => { theme.textContent = html.dataset.theme === 'dark' ? '切換成淺色' : '切換成深色'; };
    theme.onclick = () => { html.dataset.theme = html.dataset.theme === 'dark' ? 'light' : 'dark'; store.set('lesson-theme', html.dataset.theme); label(); };
    label(); foot.append(theme); $('.side').append(nav, foot);
    const links = $$('a', nav);
    const spy = () => {
      let c = 0;
      secs.forEach((s, i) => { if (s.getBoundingClientRect().top < innerHeight * .35) c = i; });
      links.forEach((a, i) => i === c ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
    };
    addEventListener('scroll', spy, { passive: true }); spy();
  })();

  window.Lesson = { $, anim, tabs, box, arr, players };
})();
