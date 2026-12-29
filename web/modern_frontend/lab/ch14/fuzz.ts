// 兩件事：同步更新時，上一章的隨機樹仍然全對；可以中斷時，插進來的更新一個都不能掉。
import { check, finish } from "../tools/check.ts";
import { firstWrong } from "../ch13/random.ts";
import { createRoot, jsx, useEffect, useState, type Props } from "./mini/react.ts";

// 上一章做的元素可以直接交給這一章：印章用 Symbol.for，兩份程式認得同一個。
const sync = firstWrong((box) => createRoot(box, { slice: Infinity }));
check("上一章的 3000 棵隨機樹", sync.wrong === 0 && sync.changed > 2400, `${sync.changed} 次畫面有變`);

let seed = 14, renders = 0;
const random = (n: number): number => (seed = (seed * 48271) % 2147483647) % n;
const live = new Set<number>(), add: ((f: (n: number) => number) => void)[] = [];
function Cell({ id }: Props) {
  const [n, setN] = useState(0);
  renders++;
  add[id as number] = setN; // oxlint-disable-line react/immutability -- 測試要從外面更新它
  useEffect(() => { live.add(id as number); return () => live.delete(id as number); }, [id]);
  return jsx("i", { children: n });
}
const box = document.createElement("div"), CELLS = 40, expected = Array<number>(CELLS).fill(0);
createRoot(box, { slice: 0 }).render(Array.from({ length: CELLS }, (_, id) => jsx(Cell, { id }, id))); // slice 0：每做一個節點就讓出
const turn = () => new Promise<void>((r) => setImmediate(r));
while (!box.childNodes.length) await turn();

let bad = 0;
renders = 0;
for (let i = 0; i < 2000; i++) {
  const id = random(CELLS), by = 1 + random(9);
  add[id]!((n) => n + by);
  expected[id]! += by;
  for (let k = random(4) ? random(12) : 0; k > 0; k--) await turn(); // 渲染做到一半時，下一個更新就插進來
}
for (let i = 0; i < 500; i++) await turn();
box.childNodes.forEach((cell, id) => { if (cell.textContent !== String(expected[id])) bad++; });
check("2000 次更新一直打斷渲染，結果沒有少算", bad === 0 && box.childNodes.length === CELLS, `${CELLS} 格都對，Cell 共執行 ${renders} 次`);
check("effect 沒有重複登記", live.size === CELLS);
finish();
