// 檢查器自己可靠嗎？每種壞法都要在指定的情境變紅；寫法不同但正確的版本要全綠。
// --blind 跑「已知抓不到」的幾種，證明它們真的是全綠。
// 預設每種壞法只跑指定的那個情境。--full 跑全部情境，看還有哪些一起變紅；--quick 只跑標了 quick 的幾種。
import fs from "node:fs";
import path from "node:path";
import { LAB } from "../tools/build.ts";
import { withBrowser } from "../tools/stage.ts";
import { rootOf, typesOf } from "./board.ts";
import { checkBoard, SCENARIOS, type Item } from "./check.ts";
import { patience } from "./fault.ts";

process.setMaxListeners(100); // 每次打包都會登記一個「結束時清掉暫存檔」
process.env.NODE_ENV = "development"; // 同時打包好幾份，先固定，免得互相改來改去
const FULL = process.argv.includes("--full"), QUICK = process.argv.includes("--quick");
type Swap = [file: string, from: string, to: string];
type Variant = { name: string; quick?: true; from?: "solution" | "alt"; red: string; swaps: Swap[] };
const ROWS = "client.getQueryData(dayOf(booking.date).queryKey)";

const BROKEN: Variant[] = [
  { name: "把換日期包進 Transition，仍用畫面上的日期加一天", quick: true, from: "alt", red: "快按三次", swaps: [["BoardContext.tsx", "show(d); move(d);", "show(d); startTransition(() => move(d));"], ["BoardContext.tsx", "import { createContext,", "import { startTransition, createContext,"]] },
  { name: "讀取中先留著前一天的格子（placeholderData）", quick: true, red: "快按三次", swaps: [["data.ts", "useQuery(dayOf(date), client);", "useQuery({ ...dayOf(date), placeholderData: (old) => old }, client);"]] },
  { name: "離開就把那天的快取丟掉（gcTime: 0）", red: "回到看過", swaps: [["data.ts", "staleTime: 30_000, retry", "staleTime: 30_000, gcTime: 0, retry"]] },
  { name: "只重抓眼前這天，別天沒有標成過期", red: "回到看過", swaps: [["data.ts", 'client.invalidateQueries({ queryKey: ["day"] })', 'client.refetchQueries({ queryKey: ["day"], type: "active" })']] },
  { name: "queryFn 沒有把 signal 傳下去", red: "離開就取消", swaps: [["data.ts", "queryFn: async ({ signal }) => open(await api(\"GET /api/bookings\", { query: { date }, signal: limit(signal) }))", "queryFn: async () => open(await api(\"GET /api/bookings\", { query: { date } }))"]] },
  { name: "每則通知都重抓", red: "別人改了", swaps: [["live.ts", "soon = merged(notify, GAP)", "soon = notify"]] },
  { name: "合併通知時丟掉後來的", red: "別人改了", swaps: [["live.ts", "if (waiting) { again = true; return; }", "if (waiting) return;"]] },
  { name: "斷線交給 EventSource 自己重連", red: "斷線", swaps: [["live.ts", 'source.close(); say("down"); timer = setTimeout(open, delay(tries++));', 'say("down");']] },
  { name: "連回來了，沒有重抓", quick: true, red: "斷線", swaps: [["live.ts", 'say("up"); say("changed");', 'say("up");']] },
  { name: "只有負責連線的分頁知道斷線", red: "斷線", swaps: [["live.ts", "    channel.postMessage(m); // 頻道", "    if (m === \"changed\") channel.postMessage(m); // 頻道"]] },
  { name: "把猜測寫進快取，失敗時還原整份快照", quick: true, red: "取消：", swaps: [
    ["data.ts", "rows: data.rows.filter((b) => !going.includes(b.id))", "rows: going.length < 0 ? [] : data.rows"],
    ["data.ts", "      const r = await api(\"DELETE", `      const before = ${ROWS};\n      client.setQueryData(dayOf(booking.date).queryKey, (d) => d && { ...d, rows: d.rows.filter((b) => b.id !== booking.id) });\n      const r = await api("DELETE`],
    ["data.ts", "      return { booking, is: \"failed\"", "      client.setQueryData(dayOf(booking.date).queryKey, before);\n      return { booking, is: \"failed\""]] },
  { name: "離線時的取消用預設的 networkMode", red: "取消：", swaps: [["data.ts", '    mutations: { networkMode: "always" },\n', ""]] },
  { name: "離線時的讀取用預設的 networkMode", red: "取消：", swaps: [["data.ts", 'queries: { networkMode: "always", ', "queries: { "]] },
  { name: "說明寫在 mutate() 的第二個參數", red: "取消：", swaps: [["data.ts", "    onMutate: (b) => say(b, null),\n    onSuccess: (n) => say(n.booking, n),", "    onMutate: (b) => say(b, null),"], ["data.ts", "cancel: cancel.mutate,", "cancel: (b) => cancel.mutate(b, { onSuccess: (n) => say(n.booking, n) }),"]] },
  { name: "沒收到回應就說取消失敗", red: "沒收到回應", swaps: [["data.ts", ' || left === false) {', ") {"]] },
  { name: "取消成功但重抓失敗，沒有把那筆拿掉", red: "沒收到回應", swaps: [["data.ts", "        client.setQueryData(dayOf(booking.date).queryKey, (d) => d && { ...d, rows: d.rows.filter((b) => b.id !== booking.id) });\n", ""]] },
  { name: "復原時忘了是替誰訂的", red: "復原", swaps: [["data.ts", "body = { room, title, date, start, end, bookedFor }", "body = { room, title, date, start, end, bookedFor: bookedFor && null }"]] },
  { name: "被人訂走了，只說「復原失敗」", red: "復原", swaps: [["data.ts", "`訂不回來。${explain(r.error, body).text}`", '"復原失敗"']] },
  { name: "If-Match 用清單裡最新的版本", quick: true, red: "E-4120", swaps: [["data.ts", "String(base.version)", "String(client.getQueryData(dayOf(base.date).queryKey)?.rows.find((b) => b.id === base.id)?.version ?? base.version)"]] },
  { name: "只送改過的欄位，沒有把時段當成一組", quick: true, red: "E-4120", swaps: [["data.ts", '[["title"], ["room", "date", "start", "end"]]', '[["title"], ["room"], ["date"], ["start"], ["end"]]']] },
  { name: "「用我的修改」拿整份表單蓋過去", red: "E-4120", swaps: [["data.ts", "({ ...theirs, ...touched(base, mine) })", "({ ...theirs, ...(base && mine) })"]] },
  { name: "沒發現上次其實已經改到", red: "E-4120", swaps: [["data.ts", 'return done ? { is: "saved" }', 'return done && !current ? { is: "saved" }']] },
  { name: "看不懂的那筆悄悄丟掉", quick: true, red: "壞資料", swaps: [["data.ts", "unreadable: data.unreadable", "unreadable: 0"]] },
  { name: "讀不到就當成整天空著", red: "壞資料", swaps: [["data.ts", 'return { status: isError && !isFetching ? "failed" : "loading" };', 'return isError ? { status: "ready", rows: [], unreadable: 0, old: false } : { status: "loading" };']] },
  { name: "重抓失敗，沒說內容可能過期", red: "壞資料", swaps: [["data.ts", "old: isError }", "old: false }"]] },
];
/** 有問題，但檢查器看不出來。列在這裡，才不會有人把全綠當成沒問題。 */
const BLIND: Variant[] = [
  { name: "重連的間隔沒有隨機", red: "", swaps: [["live.ts", "(0.5 + Math.random() / 2)", "0.75"]] },
  { name: "讀取沒有逾時", red: "", swaps: [["data.ts", "AbortSignal.any([signal, AbortSignal.timeout(10_000)])", "signal"]] },
  { name: "復原沒有帶冪等鍵", red: "", swaps: [["data.ts", ', headers: { "idempotency-key": `undo-${b.id}` }', ""]] },
  { name: "看不見的分頁也照樣重抓", red: "", swaps: [["live.ts", "if (document.hidden) missed = true; else soon();", "soon();"]] },
];
/** Transition 也可以是對的：按了幾次要自己記，不能從畫面上的日期算；等待時要有標示。 */
const TRANSITION: Variant = { name: "alt 再換成 Transition：等待時留著舊的一天", from: "alt", red: "", swaps: [
  ["BoardContext.tsx", "import { createContext, useContext, useEffect, useState,", 'import { addDays } from "../../shared/domain.ts";\nimport { createContext, useContext, useEffect, useRef, useState, useTransition,'],
  ["BoardContext.tsx", "setDate: (d: string) => void;", "step: (n: number) => void; waiting: boolean;"],
  ["BoardContext.tsx", "  const setDate = (d: string) => { show(d); move(d); };", "  const [waiting, start] = useTransition(), wanted = useRef(date);\n  const step = (n: number) => { const d = wanted.current = addDays(wanted.current, n); show(d); start(() => move(d)); };"],
  ["BoardContext.tsx", "useEffect(() => show(date), [date]);", "useEffect(() => { wanted.current = date; show(date); }, [date]);"],
  ["BoardContext.tsx", "date, setDate, rooms", "date, step, waiting, rooms"],
  ["Header.tsx", "const { date, setDate,", "const { date, step, waiting,"],
  ["Header.tsx", '<div className="days">', '<div className="days" aria-busy={waiting}>'],
  ["Header.tsx", "setDate(addDays(date, -1))", "step(-1)"], ["Header.tsx", "setDate(addDays(date, 1))", "step(1)"],
  ["Header.tsx", 'import { addDays } from "../../shared/domain.ts";\n', ""],
] };

/** 拼出改過的版本。要換的地方必須剛好出現一次，否則就停：沒弄壞卻說「沒抓到」會誤導人。 */
async function withVariant<R>({ name, from = "solution", swaps }: Variant, run: (root: string) => R | Promise<R>): Promise<R> {
  const { root, cleanup } = rootOf(`practice-e/${from}`);
  try {
    for (const [file, a, b] of swaps) {
      const f = path.join(LAB, root, "src", file), code = fs.readFileSync(f, "utf8"), n = code.split(a).length - 1;
      if (n !== 1) throw new Error(`「${name}」要換掉的地方在 ${file} 出現 ${n} 次，應該是 1 次`);
      fs.writeFileSync(f, code.replace(a, () => b));
    }
    return await run(root);
  } finally { cleanup(); }
}

const ALT: Variant = { name: "alt：自己的快取＋Suspense", from: "alt", red: "", swaps: [] };
if (process.argv.includes("--blind")) {
  await withBrowser(async (browser) => { for (const v of BLIND) { const red = (await withVariant(v, (root) => checkBoard(root, browser))).filter((i) => !i.ok); console.log(`${v.name}：${red.length ? `現在抓得到了（${red.map((i) => i.name).join("；")}）` : "全綠，沒有抓到"}`); } });
  process.exit();
}
const results = new Map<Variant, Item[]>(), GOOD = QUICK ? [ALT] : [ALT, TRANSITION], BAD = QUICK ? BROKEN.filter((v) => v.quick) : BROKEN;
await withBrowser(async (browser) => {
  for (const v of GOOD) results.set(v, await withVariant(v, (root) => checkBoard(root, browser))); // 一次就開四頁，不和別的一起跑
  patience.times = 0.5;
  const jobs = [...BAD];
  await Promise.all(Array.from({ length: FULL ? 1 : 4 }, async () => { for (let v = jobs.shift(); v; v = jobs.shift()) { const one = v; results.set(one, await withVariant(one, (root) => checkBoard(root, browser, FULL ? "" : one.red))); } }));
});
let wrong = 0;
for (const v of GOOD) {
  const items = results.get(v)!, red = items.filter((i) => !i.ok), types = await withVariant(v, typesOf); // 剛剛每一個都跑過了
  if (items.length < SCENARIOS.length || red.length || !types.ok) { wrong++; console.log(`被誤擋｜${v.name}：${red.map((i) => `${i.name}：${i.detail}`).join("；") || types.output || "沒有跑完"}`); } else console.log(`全綠｜${v.name}`);
}
const short = (i: Item) => i.name.split("：")[0]!; // split 至少有一段
for (const v of BAD) {
  const red = results.get(v)!.filter((i) => !i.ok), hit = red.find((i) => i.name.includes(v.red));
  if (!hit) wrong++;
  console.log(`${v.name}${FULL ? `（${red.length} 項變紅：${red.map(short).join("、")}）` : ""}\n  ${hit ? `${short(hit)}｜${hit.detail.slice(0, 120)}` : `沒有抓到（${red.map(short).join("、") || "全綠"}）`}`);
}
console.log(wrong ? `${wrong} 個不如預期` : `${BAD.length} 種壞法都抓得到，${GOOD.length} 種正確的寫法全綠`);
process.exitCode = wrong ? 1 : 0;
