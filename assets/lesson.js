/* 互動教材共用動畫引擎。不用 module，直接用 file:// 開也能跑。

   Lesson.anim(root, { h, code, steps })   使用者點一下，演一步
     h      舞台高度；寬度固定 560
     code   左側程式碼（字串）
     steps  [{ line, say, move, chain, hold, nodes }]
              line   目前執行到第幾行（1 起，可省略）
              say    旁白（HTML）
              move   這一步的移動時間 ms（預設 1000）
              chain  true 表示演完自動接下一步，用在重複的動作
              hold   chain 時，接下一步之前停多久 ms（預設 300）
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
    let o = b ? (a ? 1 : b.from ? Math.min(1, f * 6) : f) : Math.max(0, 1 - f0 * 3.5);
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

  /* ---- 逐步播放：點一下演一步，演完停住 ---- */
  function anim(root, { h, code, steps }) {
    const wrap = el('div', 'anim'), pre = sheet(code), svg = sv('svg', { viewBox: `0 0 560 ${h}`, 'aria-hidden': 'true' });
    const say = el('p', 'say'), ctl = el('div', 'ctl');
    const bPrev = el('button', 'btn', '上一步'), bNext = el('button', 'btn main', '下一步'), pos = el('span', 'pos');
    say.setAttribute('aria-live', 'polite');
    ctl.append(bPrev, bNext, pos);
    wrap.append(pre, svg, say, ctl);
    root.append(wrap);
    const lines = $$('.ln', pre);
    // 使用者停得到的步驟；chain 的步驟會自己接到下一步
    const stops = steps.map((s, i) => i).filter(i => !steps[i].chain);

    let i = 0, els = [], raf = 0;
    function enter(n, from) {
      i = n;
      const A = from ? from.nodes : [], B = steps[i].nodes;
      const am = new Map(A.map(x => [x.k, x])), bk = new Set(B.map(x => x.k));
      els = [...A.filter(x => !bk.has(x.k)).map(x => [make(x), x, null]), ...B.map(x => [make(x), am.get(x.k), x])];
      svg.replaceChildren(...els.map(e => e[0]));
      lines.forEach((l, k) => l.classList.toggle('now', k + 1 === steps[i].line));
      say.innerHTML = steps[i].say;
      const at = stops.findIndex(k => k >= i);
      pos.textContent = `${at + 1} / ${stops.length}`;
      bPrev.disabled = at === 0;
      bNext.textContent = at === stops.length - 1 ? '從頭看' : '下一步';
    }
    const frame = f => els.forEach(([g, a, b]) => paint(g, a, b, f));
    function show(n) { cancelAnimationFrame(raf); enter(n); frame(1); }
    function play(n) {
      cancelAnimationFrame(raf);
      enter(n, steps[n - 1]);
      const { move = 1000, hold = 300, chain } = steps[n];
      if (still.matches) { frame(1); if (chain) play(n + 1); return; }
      const t0 = performance.now();
      const tick = now => {
        const t = Math.max(0, now - t0);
        frame(Math.min(1, t / move));
        if (t < move + (chain ? hold : 0)) raf = requestAnimationFrame(tick);
        else if (chain) play(n + 1);
      };
      frame(0);
      raf = requestAnimationFrame(tick);
    }
    // 連鎖播到一半再點，就直接跳到這一串的終點
    const next = () => {
      if (steps[i].chain) show(stops.find(k => k >= i));
      else if (i === steps.length - 1) show(0);
      else play(i + 1);
    };
    bNext.onclick = svg.onclick = next;
    bPrev.onclick = () => { show(stops[stops.findIndex(k => k >= i) - 1]); if (bPrev.disabled) bNext.focus(); };
    show(0);
    // 旁白區固定成最長那句的高度，換步驟時按鈕才不會上下跳
    let width = 0;
    const fit = () => {
      if (wrap.clientWidth === width) return;
      width = wrap.clientWidth;
      say.style.minHeight = '';
      const max = Math.max(...steps.map(s => { say.innerHTML = s.say; return say.offsetHeight; }));
      say.innerHTML = steps[i].say;
      say.style.minHeight = max + 'px';
    };
    fit();
    new ResizeObserver(fit).observe(wrap);
  }

  /* ---- 分頁：同一塊舞台換不同動畫 items = [[標籤, () => 動畫設定], ...] ---- */
  function tabs(root, items) {
    const row = el('div', 'row tabs'), hold = el('div');
    const btns = items.map(([label, get]) => {
      const b = el('button', 'btn', esc(label));
      b.onclick = () => show(b, get);
      row.append(b);
      return b;
    });
    function show(b, get) {
      btns.forEach(x => x.setAttribute('aria-pressed', String(x === b)));
      hold.replaceChildren();
      anim(hold, get());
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
  $('main').id = 'main';
  $('main').tabIndex = -1;
  document.body.prepend(el('a', 'skip', '跳到內容'));
  $('.skip').href = '#main';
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

  window.Lesson = { $, anim, tabs, box, arr };
})();
