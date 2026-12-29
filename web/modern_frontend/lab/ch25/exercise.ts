// 練習 2 的參考解答，以及「進階」的三方比較。兩個都不需要瀏覽器。
import { check, finish } from "../tools/check.ts";
import { latest } from "./latest.ts";
import { merge } from "./merge.ts";

const ORDERS = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]];
const tick = () => new Promise((r) => setTimeout(r, 0));
const results: string[] = [];
for (const order of ORDERS) {
  const open: (() => void)[] = [];
  const get = latest((_signal, n: number) => new Promise<number>((ok) => { open[n] = () => ok(n); })); // 故意不理 signal，確認不是靠它
  const seen = Promise.all([0, 1, 2].map((n) => get(n)));
  for (const n of order) { open[n]!(); await tick(); }
  results.push((await seen).map((r) => (r.is === "fresh" ? String(r.value) : "-")).join(""));
}
console.log(`6 種順序的結果：${results.join(" ")}`);
check("每種順序都只有最後一次算數", results.every((r) => r === "--2"));
const fail = latest(async (_s, bad: boolean) => { await tick(); if (bad) throw new Error("HTTP 500"); return 1; });
const [old, now] = await Promise.all([fail(true), fail(false)]);
check("過期的失敗不會丟出來", old!.is === "stale" && now!.is === "fresh");
check("最後一次的失敗要丟出來", await fail(true).then(() => false, (e: Error) => e.message === "HTTP 500"));

const base = { title: "客戶簡報", room: "tokyo", date: "2026-12-03", start: "14:00", end: "16:00" };
const say = (name: string, mine: typeof base, theirs: typeof base) => {
  const { merged, clash } = merge(base, mine, theirs);
  console.log(`${name}：${clash.length ? `要問使用者（${clash.join("、")}）` : `自動合併成 ${merged.start}–${merged.end}「${merged.title}」`}`);
  return { merged, clash };
};
const a = say("我改主旨，別人改時段", { ...base, title: "第二輪簡報" }, { ...base, start: "15:00" });
const b = say("我改結束，別人改開始", { ...base, end: "17:00" }, { ...base, start: "15:00" });
const c = say("兩邊改成一樣", { ...base, end: "17:00" }, { ...base, end: "17:00" });
check("不同組可以合併", a.clash.length === 0 && a.merged.title === "第二輪簡報" && a.merged.start === "15:00");
check("同一組要問人", b.clash.join() === "時段");
check("改成一樣不算衝突", c.clash.length === 0);
finish();
