// fast-check 停下來的反例是不是「局部最小」？把每一個「只動一個地方」的縮小候選都跑一次。
import { allocate } from "./allocate.ts";

const fails = (t: number, ws: number[]): boolean => {
  if (!ws.some((w) => w > 0)) return false; // 產生器的 filter 不允許全 0
  const s = allocate(t, ws);
  return [...new Set(ws)].some((w) => {
    const g = s.filter((_, i) => ws[i] === w);
    return Math.max(...g) - Math.min(...g) > 1;
  });
};

const found: [number, number[]][] = [[2, [2, 1, 2]], [2, [5, 1, 5]], [-2, [9, 9, 1]]];
for (const [t, ws] of found) {
  const cands: [number, number[]][] = [];
  for (let nt = -Math.abs(t) + 1; nt < Math.abs(t); nt++) cands.push([nt, ws]); // 金額往 0 靠
  ws.forEach((w, i) => {
    cands.push([t, ws.filter((_, j) => j !== i)]); // 刪掉一個人
    for (let v = 0; v < w; v++) cands.push([t, ws.map((x, j) => (j === i ? v : x))]); // 只降一個權重
  });
  const still = cands.filter(([a, b]) => fails(a, b));
  console.log(`${JSON.stringify([t, ws])}：候選 ${cands.length} 個，仍失敗的 ${still.length} 個`);
}
