// 12 條行為測試。只用公開的 API，不看內部怎麼做，所以同一份測試也能跑在真的 React 上。
import assert from "node:assert/strict";
// @ts-expect-error 沒有裝 jsdom 的型別，這裡只用到 window
import { JSDOM } from "jsdom";
import type * as Mini from "./solution/react.ts";

export type Api = Pick<typeof Mini, "createContext" | "createRoot" | "Fragment" | "jsx" | "memo" | "useCallback" | "useContext" | "useEffect" | "useMemo" | "useState">;
type Props = Mini.Props;
type Child = Mini.Child;

// 要在載入 react-dom 之前放好，它載入時就會看有沒有 document。
const { window: win } = new JSDOM("<!doctype html><body></body>") as { window: Window & typeof globalThis };
Object.assign(globalThis, { window: win, document: win.document });

const turn = () => new Promise<void>((ok) => setImmediate(ok));
/** 等它忙完。迷你版用 MessageChannel、真的 React 用 setImmediate 排工作，多讓幾輪兩邊都夠。 */
export async function settle(): Promise<void> { for (let i = 0; i < 12; i++) await turn(); }

const click = (el: Element) => el.dispatchEvent(new win.MouseEvent("click", { bubbles: true }));
const eq = (got: unknown, want: unknown, what: string) => assert.deepEqual(got, want, `${what}：要 ${JSON.stringify(want)}，得到 ${JSON.stringify(got)}`);

/** 每條測試的共用道具：一個根節點，和「誰執行了幾次」的計數。 */
export function kit(api: Api, slice = 5) {
  const box = win.document.createElement("div");
  win.document.body.append(box);
  const root = api.createRoot(box, { slice }), runs: Record<string, number> = {};
  return {
    box, runs,
    hit(name: string) { runs[name] = (runs[name] ?? 0) + 1; },
    async show(node: Child) { root.render(node); await settle(); },
    draw(node: Child) { root.render(node); },
    /** 這段時間內 DOM 被動了幾次。屬性重設成同樣的值也算一次。 */
    async touched(work: () => Promise<void>): Promise<number> {
      let n = 0;
      const seen = new win.MutationObserver((records) => { n += records.length; }); // 紀錄在微任務裡送來，事後才 takeRecords() 會是空的
      seen.observe(box, { attributes: true, childList: true, characterData: true, subtree: true });
      await work();
      n += seen.takeRecords().length;
      seen.disconnect();
      return n;
    },
    text: () => box.textContent,
    $(selector: string): Element { const el = box.querySelector(selector); assert.ok(el, `畫面上找不到 ${selector}`); return el; },
    async press(selector: string) { click(this.$(selector)); await settle(); },
  };
}

export const TESTS: [name: string, run: (api: Api) => Promise<void>][] = [
  ["context：沒有 Provider 用預設值，有就用最近的", async (api) => {
    const { jsx, createContext, useContext } = api, k = kit(api);
    const Room = createContext("預設"), Other = createContext("另一個");
    const Show = () => jsx("i", { children: `${useContext(Room)}/${useContext(Other)} ` });
    await k.show([
      jsx(Show, {}, "a"),
      jsx(Room, { value: "外", children: [jsx(Show, {}, "b"), jsx(Room, { value: "內", children: jsx("p", { children: jsx(Show, {}) }) }, "c"), jsx(Show, {}, "d")] }, "e"),
    ]);
    eq(k.text(), "預設/另一個 外/另一個 內/另一個 外/另一個 ", "四個位置讀到的值");
  }],

  ["context：值變了，隔著 memo 也會更新", async (api) => {
    const { jsx, createContext, memo, useContext } = api, k = kit(api);
    const Theme = createContext("?");
    const Reader = () => { k.hit("Reader"); return jsx("i", { children: useContext(Theme) }); };
    const Middle = memo(() => jsx("p", { children: jsx(Reader, {}) }));
    const view = (value: string) => jsx(Theme, { value, children: jsx("main", { children: jsx(Middle, {}) }) });
    await k.show(view("亮"));
    await k.show(view("亮")); // 先跳過兩次，樹已經換過兩代
    await k.show(view("亮"));
    eq(k.runs.Reader, 1, "值沒變時 Reader 執行次數");
    await k.show(view("暗"));
    eq(k.text(), "暗", "換值之後");
    await k.show(view("暗"));
    eq(k.runs.Reader, 2, "再畫一次，值沒變，Reader 執行次數");
  }],

  ["context：memo 裡面還有一層 Provider，內外各讀各的", async (api) => {
    const { jsx, createContext, memo, useContext } = api, k = kit(api);
    const Theme = createContext("?"), Size = createContext("?");
    const Reader = () => jsx("i", { children: `${useContext(Theme)}${useContext(Size)}` });
    const Island = memo(() => jsx(Theme, { value: "固定", children: jsx(Reader, {}) }));
    const seen: (string | null)[] = [];
    for (const [theme, size] of [["亮", "大"], ["暗", "大"], ["暗", "小"]]) {
      await k.show(jsx(Theme, { value: theme, children: jsx(Size, { value: size, children: jsx(Island, {}) }) }));
      seen.push(k.text());
    }
    eq(seen, ["固定大", "固定大", "固定小"], "三次的畫面"); // 不比執行次數：真的 React 在這裡會多跑，見正文
  }],

  ["memo：props 淺比較相同，整棵子樹不執行，DOM 也不碰", async (api) => {
    const { jsx, memo } = api, k = kit(api), room = { name: "Tokyo" };
    const Leaf = () => { k.hit("Leaf"); return jsx("a", { title: "葉", children: "葉" }); };
    const Plain = () => { k.hit("Plain"); return "平"; };
    const Row = memo(({ room }: Props) => { k.hit("Row"); return [(room as { name: string }).name, jsx(Leaf, {}, "leaf")]; });
    const view = () => [jsx(Row, { room, score: NaN }, "row"), jsx(Plain, {}, "plain")]; // NaN 也算相同
    await k.show(view());
    const touched = await k.touched(async () => { await k.show(view()); await k.show(view()); });
    eq(touched, 0, "第二、三次動到 DOM 的次數");
    eq(k.runs, { Row: 1, Leaf: 1, Plain: 3 }, "畫三次的執行次數");
    eq(k.text(), "Tokyo葉平", "畫面");
  }],

  ["memo：props 有任何不同就重跑", async (api) => {
    const { jsx, memo } = api, k = kit(api);
    const Row = memo((props: Props) => { k.hit("Row"); return `${Object.keys(props).join()} `; });
    const steps: [string, Props][] = [["一開始", { a: 1 }], ["多一個", { a: 1, b: undefined }], ["換名字", { a: 1, c: undefined }], ["少一個", { a: 1 }], ["換值", { a: 2 }], ["新的物件", { a: {} }], ["內容相同的另一個物件", { a: {} }]];
    for (const [i, [name, props]] of steps.entries()) {
      await k.show(jsx(Row, props));
      eq(k.runs.Row, i + 1, `${name}之後的執行次數`);
    }
    eq(k.text(), "a ", "畫面");
  }],

  ["memo：跳過之後，裡面的 state 還在，也還能更新", async (api) => {
    const { jsx, memo, useState } = api, k = kit(api);
    const Counter = ({ id }: Props) => {
      const [n, setN] = useState(0);
      return jsx("button", { id, onClick: () => setN((x) => x + 1), children: n });
    };
    const Row = memo(() => { const [n, setN] = useState(10); return [jsx("b", { onClick: () => setN((x) => x + 1), children: n }, "b"), jsx("div", { children: jsx(Counter, { id: "deep" }) }, "c")]; });
    const view = () => jsx("main", { children: jsx(Row, {}) });
    await k.show(view());
    await k.press("#deep");
    await k.show(view()); // 跳過
    await k.show(view());
    eq(k.text(), "101", "跳過兩次之後（10 接著 1）");
    await k.press("#deep");
    await k.press("b");
    await k.show(view());
    await k.press("#deep");
    eq(k.text(), "113", "再按三下之後（11 接著 3）");
  }],

  ["memo：跳過的列換順序、前面插入新的，DOM 位置正確", async (api) => {
    const { jsx, memo } = api, k = kit(api);
    const Row = memo(({ name }: Props) => { k.hit("Row"); return [jsx("dt", { children: name as string }, 1), jsx("dd", {}, 2)]; }); // 一列兩個 DOM
    const New = ({ name }: Props) => jsx("u", { children: name as string });
    const view = (names: string) => jsx("dl", { children: [...names].map((c) => jsx(c < "a" ? New : Row, { name: c }, c)) });
    await k.show(view("abc"));
    const before = [...k.box.querySelectorAll("dt")];
    await k.show(view("Xabc"));
    eq(k.box.innerHTML, "<dl><u>X</u><dt>a</dt><dd></dd><dt>b</dt><dd></dd><dt>c</dt><dd></dd></dl>", "前面插入 X");
    await k.show(view("cXab"));
    eq(k.box.innerHTML, "<dl><dt>c</dt><dd></dd><u>X</u><dt>a</dt><dd></dd><dt>b</dt><dd></dd></dl>", "c 搬到最前面");
    const after = [...k.box.querySelectorAll("dt")];
    eq([after[0] === before[2], after[1] === before[0], k.runs.Row], [true, true, 3], "[c 是同一個 DOM, a 是同一個 DOM, Row 執行次數]");
  }],

  ["memo：跳過時 effect 不動，真的離開才清理", async (api) => {
    const { jsx, memo, useEffect } = api, k = kit(api), log: string[] = [];
    const Line = () => { useEffect(() => { log.push("連線"); return () => log.push("斷線"); }); return "線"; }; // 沒有依賴：有執行就會重連
    const Row = memo(() => jsx("p", { children: jsx(Line, {}) }));
    const view = (on: boolean) => jsx("main", { children: on && jsx(Row, {}) });
    for (const on of [true, true, true]) await k.show(view(on));
    eq(log, ["連線"], "跳過兩次之後");
    await k.show(view(false));
    eq(log, ["連線", "斷線"], "移除之後");
  }],

  ["useMemo、useCallback：依賴沒變就回傳同一個", async (api) => {
    const { jsx, memo, useCallback, useMemo } = api, k = kit(api), fns = new Set<unknown>();
    const Child = memo(({ filter }: Props) => { k.hit("Child"); return (filter as { q: string }).q; });
    const Page = ({ q, size, odd }: Props) => { // odd 固定是 NaN
      const filter = useMemo(() => { k.hit("算"); return { q, odd }; }, [q, odd]);
      fns.add(useCallback(() => size, [size]));
      return jsx(Child, { filter });
    };
    for (const [q, size] of [["a", 1], ["a", 2], ["a", 2], ["b", 2], ["a", 2]]) await k.show(jsx(Page, { q, size, odd: NaN }));
    eq([k.runs, fns.size, k.text()], [{ 算: 3, Child: 3 }, 2, "a"], "[執行次數, 幾個不同的函式, 畫面]");
  }],

  ["批次：同一個處理函式裡的更新只渲染一次", async (api) => {
    const { jsx, useState } = api, k = kit(api);
    let bump: (f: (x: number) => number) => void = () => {};
    const Other = () => { const [n, setN] = useState(0); bump = setN; k.hit("Other"); return jsx("b", { children: n }); };
    const App = () => {
      const [n, setN] = useState(0);
      k.hit("App");
      const byValue = () => { setN(n + 1); setN(n + 1); setN(n + 1); };
      const byFunction = () => { setN((x) => x + 1); setN((x) => x + 1); bump((x) => x + 1); setN((x) => x + 1); };
      return [jsx("i", { onClick: byValue, children: n }, 1), jsx("u", { onClick: byFunction, children: "+" }, 2), jsx(Other, {}, 3)];
    };
    await k.show(jsx(App, {}));
    await k.press("i");
    eq([k.text(), k.runs.App], ["1+0", 2], "三次給值之後 [畫面, App 執行次數]");
    const { Other: before = 0 } = k.runs;
    await k.press("u");
    eq([k.text(), k.runs.App, (k.runs.Other ?? 0) - before], ["4+1", 3, 1], "三次給函式、再加另一個元件 [畫面, App 執行次數, Other 多幾次]");
  }],

  ["批次：await 之後也合併；處理函式裡看到的 DOM 還是舊的", async (api) => {
    const { jsx, useState } = api, k = kit(api), seen: (string | null)[] = [];
    const App = () => {
      const [n, setN] = useState(0), [m, setM] = useState(0);
      k.hit("App");
      const save = async () => {
        setN(1);
        seen.push(k.text());
        await turn();
        await settle();
        setN(2); setM(2);
        seen.push(k.text());
      };
      return jsx("button", { onClick: save, children: `${n}${m}` });
    };
    await k.show(jsx(App, {}));
    await k.press("button");
    await settle();
    eq([seen, k.text(), k.runs.App], [["00", "10"], "22", 3], "[呼叫 set 之後立刻看到的, 最後, App 執行次數]");
  }],

  ["隨機：400 輪換列、換主題、加一混在一起，結果都對", random],
];

/** 標準答案直接從模型算出來，不經過任何一份 React。 */
async function random(api: Api): Promise<void> {
  const { jsx, createContext, memo, useContext, useEffect, useState } = api, k = kit(api, 0); // slice 0：迷你版每做一個節點就讓出
  let seed = 7;
  const pick = (n: number): number => (seed = (seed * 48271) % 2147483647) % n; // 固定種子，失敗時可以重現
  const Theme = createContext("無"), add = new Map<number, (f: (n: number) => number) => void>(), live = new Set<number>();
  const Tag = memo(() => jsx("u", { children: useContext(Theme) }));
  const Row = memo(({ id, label }: Props) => {
    const [n, setN] = useState(0), key = id as number;
    useEffect(() => { add.set(key, setN); live.add(key); return () => live.delete(key); }, [key]);
    const tag = jsx(Tag, {});
    return [jsx("i", { children: `${id}${label}${n}` }, 1), key % 3 ? jsx("p", { children: tag }, 2) : jsx(Theme, { value: "島", children: tag }, 2)];
  });
  let rows = [1, 2, 3], theme = "亮", label = "";
  const count = new Map(rows.map((id) => [id, 0]));
  const draw = () => k.draw(jsx(Theme, { value: theme, children: [jsx("h1", { children: jsx(Tag, {}) }, "h"), rows.map((id) => jsx(Row, { id, label }, id))] }));
  const want = () => `<h1><u>${theme}</u></h1>${rows.map((id) => `<i>${id}${label}${count.get(id)}</i>${id % 3 ? `<p><u>${theme}</u></p>` : "<u>島</u>"}`).join("")}`;
  const done = () => k.box.innerHTML === want() && live.size === rows.length && rows.every((id) => live.has(id));
  async function converge(what: string) {
    for (let i = 0; i < 3000 && !done(); i++) await turn();
    await turn();
    const [a, b] = [want(), k.box.innerHTML], at = [...a].findIndex((c, i) => c !== b[i]);
    assert.ok(done(), a === b ? `${what}：畫面對，但 effect 登記的列不對` : `${what}：第 ${at + 1} 個字開始不同，要 ${a.slice(at, at + 24)}，得到 ${b.slice(at, at + 24)}`);
  }
  draw();
  await converge("第一次");
  for (let i = 1; i <= 400; i++) {
    const kept = rows;
    if (pick(2)) {
      const all = Array.from({ length: 8 }, (_, id) => ({ id: id + 1, order: pick(1000) }));
      rows = all.toSorted((a, b) => a.order - b.order).slice(0, pick(8)).map((r) => r.id);
      for (const id of count.keys()) if (!rows.includes(id)) count.delete(id);
      for (const id of rows) if (!count.has(id)) count.set(id, 0);
      draw();
    }
    for (let m = pick(5); m > 0; m--) {
      for (let t = pick(6); t > 0; t--) await turn(); // 停在渲染的半路上，再插進下一個更新
      const id = kept[pick(kept.length || 1)];
      if (pick(3) && id !== undefined && rows.includes(id)) { add.get(id)?.((n) => n + 1); count.set(id, (count.get(id) ?? 0) + 1); }
      else if (pick(3)) { theme = `${pick(4)}`; draw(); }
      else { label = pick(2) ? "" : "*"; draw(); }
    }
    await converge(`第 ${i} 輪`);
  }
}
