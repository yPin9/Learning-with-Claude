// 列出排程板 v1 的每一份 state，並量一次「每次渲染都重算篩選」要多久。
import fs from "node:fs";
import path from "node:path";
import type { Room } from "../shared/domain.ts";

const dir = path.join(import.meta.dirname, "../app/src");
let total = 0;
for (const file of fs.readdirSync(dir).sort()) {
  const lines = fs.readFileSync(path.join(dir, file), "utf8").split("\n").filter((l) => /\buseState\W/.test(l) && !l.startsWith("import"));
  if (!lines.length) continue;
  total += lines.length;
  console.log(`${file}：${lines.map((l) => l.match(/const \[(\w+)/)?.[1] ?? "（直接回傳）").join("、")}`);
}
if (!total) throw new Error("一份 state 都沒找到，搜尋的方式錯了");
console.log(`共 ${total} 份`);

// 和 ch16/app/src/useVisibleRooms.ts 的內容相同
const visible = (rooms: Room[], query: string) => {
  const wanted = query.trim().toLowerCase();
  return rooms.filter((r) => r.name.toLowerCase().includes(wanted));
};
for (const n of [60, 10_000]) {
  const rooms = Array.from({ length: n }, (_, i): Room => ({ id: `r${i}`, name: `Room ${i}`, capacity: 4, equipment: [] }));
  const times: number[] = [];
  for (let i = 0; i < 201; i++) { const t = performance.now(); visible(rooms, "9"); times.push(performance.now() - t); }
  const middle = times.sort((a, b) => a - b)[100]!;
  console.log(`篩選 ${n} 間：${middle < 0.01 ? "不到 0.01" : `約 ${middle.toFixed(1)}`} ms（201 次的中位數）`);
}
