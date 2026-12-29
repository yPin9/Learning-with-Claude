// 60 間 × 24 格的板子，換選另一格：重跑元件的做法與細粒度訂閱各執行幾個函式。只數次數，不比快慢。
// @ts-expect-error jsdom 沒有附型別，本課也沒有裝 @types/jsdom
import { JSDOM } from "jsdom";
import { ROOMS_60, SLOTS } from "./board.ts";
import { effect, selector, signal } from "./signal.ts";

process.env.NODE_ENV = "production"; // 要在載入 React 之前設定
const { window } = new JSDOM('<div id="root"></div>', { url: "http://localhost" });
Object.assign(globalThis, { window, document: window.document });
const { createElement: h, memo, useState } = await import("react");
const { createRoot } = await import("react-dom/client");
const { flushSync } = await import("react-dom");

let ran: Record<string, number> = {};
const tick = (name: string) => { ran[name] = (ran[name] ?? 0) + 1; };
type Mounted = { pick: (key: string) => void };

function react(optimized: boolean): (root: HTMLElement) => Mounted {
  function Slot({ on }: { on: boolean }) { tick("Slot"); return h("button", { className: on ? "on" : "" }); }
  const Cell = optimized ? memo(Slot) : Slot;
  function Row({ room, picked }: { room: string; picked: string }) {
    tick("Row");
    return h("div", null, SLOTS.map((t) => h(Cell, { key: t, on: picked === `${room} ${t}` })));
  }
  let pick!: (key: string) => void;
  function Board() {
    tick("Board");
    const [picked, setPicked] = useState("");
    pick = setPicked;
    return h("section", null, ROOMS_60.map((room) => h(Row, { key: room, room, picked })));
  }
  return (el) => { const root = createRoot(el); flushSync(() => root.render(h(Board))); return { pick: (k) => flushSync(() => pick(k)) }; };
}

function signals(useSelector: boolean): (root: HTMLElement) => Mounted {
  return (el) => {
    tick("Board");
    const picked = signal("");
    const isPicked = useSelector ? selector(picked.get) : (key: string) => picked.get() === key;
    for (const room of ROOMS_60) {
      tick("Row");
      const row = el.appendChild(document.createElement("div"));
      for (const t of SLOTS) {
        tick("Slot");
        const button = row.appendChild(document.createElement("button")), key = `${room} ${t}`;
        effect(() => { tick("訂閱"); button.classList.toggle("on", isPicked(key)); });
      }
    }
    return { pick: picked.set };
  };
}

const show = () => { const s = Object.entries(ran).map(([k, n]) => `${k} ${n}`).join("、"); const sum = Object.values(ran).reduce((a, b) => a + b, 0); ran = {}; return `${sum}（${s}）`; };
for (const [name, mount] of [["React，沒有處理", react(false)], ["React，Slot 加 memo", react(true)], ["signal，每格自己比", signals(false)], ["signal，加 selector", signals(true)]] as const) {
  const el = document.body.appendChild(document.createElement("div"));
  ran = {};
  const { pick } = mount(el);
  const first = show();
  pick("room-3 09:30");
  ran = {};
  let changed = 0;
  const watcher = new window.MutationObserver((l: unknown[]) => { changed += l.length; });
  watcher.observe(el, { attributes: true, childList: true, subtree: true });
  pick("room-7 14:00");
  const second = show();
  await new Promise((r) => setTimeout(r));
  watcher.disconnect();
  const on = [...el.querySelectorAll(".on")].length;
  if (on !== 1 || changed === 0) throw new Error(`${name}：畫面不對（標記 ${on} 格、DOM 改了 ${changed} 處），次數不能用`);
  console.log(`${name}\n  第一次建立 ${first}\n  換選一格 ${second}，DOM 改了 ${changed} 處`);
}
