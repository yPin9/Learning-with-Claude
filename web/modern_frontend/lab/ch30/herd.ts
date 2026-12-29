// 模擬（沒有真的開連線）：伺服器重啟，一千個分頁同時斷線，每 100 毫秒收到幾個重連。
import { delay } from "./app/src/live.ts";
import { check, finish } from "../tools/check.ts";

let seed = 7;
const random = () => { seed = (seed * 48271) % 2147483647; return seed / 2147483647; }; // 固定種子，數字才能重現
const peak = (wait: () => number) => {
  const buckets = new Map<number, number>();
  for (let i = 0; i < 1000; i++) { const b = Math.floor(wait() / 100); buckets.set(b, (buckets.get(b) ?? 0) + 1); }
  return Math.max(...buckets.values());
};
const fixed = peak(() => 1000), first = peak(() => delay(0, random)), third = peak(() => delay(2, random));
console.log(`固定等 1 秒：最擠的 100 毫秒有 ${fixed} 個重連`);
console.log(`隨機 0.5 到 1 秒：${first} 個`);
console.log(`第三次重連，隨機 2 到 4 秒：${third} 個`);
check("打散之後尖峰明顯變低", first < fixed / 3 && third < first / 2);
finish();
