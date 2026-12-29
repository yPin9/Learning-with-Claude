// 調和的正確答案很好取得：不管上一次長怎樣，結果都該等於「照新的樹直接寫出 HTML」。
// 標準答案刻意不用迷你版自己產生：拿它從頭畫一次來比，兩邊一起錯就看不出來。
// @ts-expect-error 沒有裝 jsdom 的型別，這裡只用到 window
import { JSDOM } from "jsdom";
import { type createRoot, Fragment, isElement, jsx, type Child, type Props } from "./mini/react.ts";

Object.assign(globalThis, { document: new JSDOM("").window.document as Document });

function html(node: Child): string {
  if (Array.isArray(node)) return node.map(html).join("");
  if (!isElement(node)) return typeof node === "string" ? node : "";
  const { type, props } = node;
  if (typeof type === "function") return html(type(props));
  if (typeof type === "symbol") return html(props.children);
  return `<${type}${props.title ? ` title="${props.title}"` : ""}>${html(props.children)}</${type}>`;
}

let seed = 13;
const random = (n: number): number => (seed = (seed * 48271) % 2147483647) % n; // 固定種子，失敗時可以重現
const Pair = ({ name }: Props): Child => [jsx("dt", { children: name as string }), jsx("dd", {})]; // 一個元件、兩個 DOM

function tree(depth: number): Child {
  const rows = ["甲", "乙", "丙", "丁", "戊"].map((name, kind) => ({ name, kind, order: random(1000) }));
  return rows.toSorted((a, b) => a.order - b.order).slice(0, random(6)).map(({ name, kind }): Child => {
    const key = random(4) ? name : undefined, inside = depth ? tree(depth - 1) : name; // 四分之一沒有 key
    switch (random(8) ? kind : random(5)) { // 同一個名字多半是同一種，偶爾換型別
      case 0: return jsx("p", { title: random(2) ? name : undefined, children: inside }, key);
      case 1: return jsx(Pair, { name }, key);
      case 2: return jsx(Fragment, { children: inside }, key);
      case 3: return random(2) ? name : null;
      default: return jsx("div", { children: inside }, key);
    }
  });
}

type Root = ReturnType<typeof createRoot>;
/** 連續更新 3000 棵隨機的樹，回傳第一棵不對的編號；全對就回傳 0。 */
export function firstWrong(make: (box: HTMLElement) => Root): { wrong: number; changed: number } {
  seed = 13;
  const box = document.createElement("div"), root = make(box);
  let changed = 0;
  for (let i = 1; i <= 3000; i++) {
    const next = tree(2), before = box.innerHTML;
    try { root.render(next); } catch { return { wrong: i, changed }; } // 弄壞的版本可能直接丟例外，也算抓到
    if (box.innerHTML !== before) changed++;
    if (box.innerHTML !== html(next)) return { wrong: i, changed };
  }
  return { wrong: 0, changed };
}
