// 檢查「檢查器」：把參考解答故意弄壞，指定的那一關要變紅，而且要說對原因；寫法不同的正確版本要全過。
// 用法：node final/teeth.ts [--quick | --blind]
import fs from "node:fs";
import path from "node:path";
import { withBrowser } from "../tools/stage.ts";
import { open } from "./board.ts";
import { patience } from "./desk.ts";
import { gate, GATES, passed, type Gate } from "./gate.ts";

type Swap = [file: string, from: string, to: string];
type Variant = { name: string; gate: Gate; says: RegExp; quick?: true; from?: string; swaps: Swap[] };
const SRC = "app/src/";
const BROKEN: Variant[] = [
  { name: "用 any 讓型別檢查閉嘴", gate: "型別", says: /消音/, swaps: [[`${SRC}adjust.ts`, "catch (e) {", "catch (e: any) {"]] },
  { name: "lint 的例外沒有寫原因", gate: "lint", says: /要寫明檔案與原因/, swaps: [["exceptions.json", "焦點在格子上，不在外框；外框只負責收事件。Tab 停留點由格子輪流擔任（Ch 22）", "誤判"]] },
  { name: "測試沒有守住任何已知問題", gate: "測試", says: /沒有一條變紅/, quick: true, swaps: [["tests/known.test.ts", "@app/format.ts", "@app/format.ts?x"], ["tests/known.test.ts", 'import { afterEach, expect, test, vi } from "vitest";', 'import { afterEach, expect, test as real, vi } from "vitest";\nconst test = Object.assign(() => {}, {}) as unknown as typeof real;']] },
  { name: "證據寫死成「有問題」", gate: "稽核", says: /A14 在你的版本上還在/, swaps: [["evidence.ts", "return { bad: !said,", "return { bad: true,"]] },
  { name: "證據在 v1 上重現不了", gate: "稽核", says: /A14 的證據在 v1 上沒有重現/, swaps: [["evidence.ts", "return { bad: !said,", "return { bad: false,"]] },
  { name: "PATCH 沒有帶 If-Match", gate: "端對端", says: /If-Match/, quick: true, swaps: [[`${SRC}api.ts`, `, headers: { "if-match": String(base.version) } });`, " });"]] },
  { name: "拖曳算錯一格", gate: "端對端", says: /Seoul|#6/i, swaps: [[`${SRC}useDrag.ts`, "Math.round((e.clientX - g.x) / g.slot)", "Math.round((e.clientX - g.x) / g.slot) + 1"]] },
  { name: "拖曳時按 Escape 沒有用", gate: "端對端", says: /反悔/, swaps: [[`${SRC}useDrag.ts`, 'if (e.key === "Escape") stop();', ""]] },
  { name: "有衝突時直接蓋過去", gate: "端對端", says: /E-4120/, swaps: [[`${SRC}adjust.ts`, 'return { is: "clash", theirs: current };', "return save(current, mine);"]] },
  { name: "改完之後焦點掉到頁面最上面", gate: "端對端", says: /焦點/, swaps: [[`${SRC}Board.tsx`, "if (inside.current && document.activeElement === document.body) focusActive();", ""]] },
  { name: "斷線時說「沒有改成」", gate: "隱藏故障", says: /不確定/, quick: true, swaps: [[`${SRC}AdjustDialog.tsx`, "沒有收到明確的答覆，不確定有沒有改成。內容都還在，再按一次儲存就好，不會改兩次。", "沒有改成，請再試一次。"]] },
  { name: "拿自己剛改的內容來問衝突", gate: "隱藏故障", says: /自己剛改的/, swaps: [[`${SRC}adjust.ts`, 'if (same(current, mine)) return { is: "saved", booking: current };', ""]] },
  { name: "拖曳失敗時悄悄彈回去", gate: "隱藏故障", says: /悄悄彈回去/, swaps: [[`${SRC}Board.tsx`, "else setOpen({ booking, tried: { to, result } });", ""]] },
  { name: "閘道回 503 就說系統沒有接受", gate: "隱藏故障", says: /訂房/, swaps: [[`${SRC}errors.ts`, "if (!/^E-4\\d{3}$/.test(code)) return OFFLINE;", ""]] },
  { name: "舊的清單晚到，蓋掉剛改好的", gate: "隱藏故障", says: /又出現在/, swaps: [[`${SRC}useBookings.ts`, "flying.current?.abort();", ""], [`${SRC}useBookings.ts`, "return () => mine.abort();", ""]] },
  { name: "格子沒有指定欄位，被預約往右擠", gate: "隱藏故障", says: /對不上/, quick: true, from: "alt", swaps: [[`${SRC}Slot.tsx`, "style={{ gridColumn: (toMinutes(start) - OPEN) / SLOT + 2 }}", ""]] },
  { name: "看不懂的資料悄悄少一筆", gate: "隱藏故障", says: /少了/, swaps: [[`${SRC}api.ts`, "unreadable: all.length - rows.length", "unreadable: 0"]] },
  { name: "會議室讀不到時一片空白", gate: "隱藏故障", says: /讀不到/, swaps: [[`${SRC}BoardContext.tsx`, "failed: failed || day.failed", "failed: day.failed"]] },
  { name: "報表的程式又回到首頁", gate: "大小", says: /會議室使用率|超過/, swaps: [[`${SRC}ReportButton.tsx`, 'import("./report.ts").then((m) => m.buildReport)', "Promise.resolve(buildReport)"], [`${SRC}ReportButton.tsx`, 'import { formatDate } from "./format.ts";', 'import { formatDate } from "./format.ts";\nimport { buildReport } from "./report.ts";']] },
  { name: "預算訂得很寬，永遠不會超過", gate: "大小", says: /上限卻訂/, swaps: [["DECISION.md", "- 預算：82 kB", "- 預算：200 kB"]] },
  { name: "政策只列入口檔，報表被擋住", gate: "CSP", says: /報表/, quick: true, swaps: [["release.ts", 'sources.push(sha(map), ...Object.values(integrity));', `sources.push(sha(map), integrity[\`/\${Object.values(bundle).find((f) => f.type === "chunk" && f.isEntry)!.fileName}\`]!);`], ["release.ts", '.join(" ")}`, "object-src', `.join(" ")} 'strict-dynamic'\`, "object-src`]] },
  { name: "政策放行所有內嵌腳本", gate: "CSP", says: /unsafe-inline/, swaps: [["release.ts", "`script-src ${list.sources.map((s) => `'${s}'`).join(\" \")}`", "\"script-src 'self' 'unsafe-inline'\""], ["release.ts", "\"require-trusted-types-for 'script'\",", ""]] },
  { name: "只能拖，點一下打不開", gate: "無障礙", says: /點一下/, swaps: [[`${SRC}Row.tsx`, "onClick={() => onOpen({ booking: first })}", "onKeyDown={(e) => { if (e.key === \"Enter\") onOpen({ booking: first }); }}"]] },
  { name: "說明文字的顏色太淡", gate: "無障礙", says: /color-contrast/, swaps: [[`${SRC}Board.tsx`, '<p id="board-help">', '<p id="board-help" style={{ color: "#aaa" }}>']] },
  { name: "source map 跟著部署出去", gate: "錯誤還原", says: /\.map/, swaps: [["release.ts", "maps: takeMaps(built.dir)", "maps: keep(built.dir)"], ["release.ts", "const VERSION", "import fs from \"node:fs\";\nimport path from \"node:path\";\nfunction keep(dir: string) { const at = path.join(dir, \"assets\"), was = fs.readdirSync(at).filter((f) => f.endsWith(\".map\")).map((f) => [f, fs.readFileSync(path.join(at, f))] as const), maps = takeMaps(dir); for (const [f, b] of was) fs.writeFileSync(path.join(at, f), b); return maps; }\nconst VERSION"]] },
  { name: "錯誤回報帶著會議主旨", gate: "錯誤還原", says: /供應商來訪/, swaps: [[`${SRC}monitor.ts`, `.replace(/"[^"]*"/g, '"…"')`, ""]] },
  { name: "頁面裡沒有寫版本", gate: "錯誤還原", says: /版本/, swaps: [["release.ts", "stampHtml(VERSION), ", ""]] },
  { name: "刻意不做的事沒有寫理由", gate: "決策紀錄", says: /沒有寫理由/, swaps: [["DECISION.md", "- 手指拖曳：手指留給捲動，點一下打開對話框就能改", "- 手指拖曳"]] },
  { name: "打包就失敗", gate: "大小", says: /打包壞了/, swaps: [["release.ts", "const list = listed();", 'const list = listed(); if (VERSION) throw new Error("打包壞了");']] },
];
/** 有問題，但關卡看不出來。列在這裡，才不會有人把 11/11 當成沒有問題。 */
const BLIND: (Omit<Variant, "gate" | "says"> & { gates: Gate[] })[] = [
  { name: "改開始時間時，長度沒有跟著", gates: ["端對端", "隱藏故障"], swaps: [[`${SRC}AdjustDialog.tsx`, "if (next.start && to.start && to.end)", "if (!next)"]] },
  { name: "拖曳時沒有影子預覽", gates: ["端對端", "隱藏故障", "無障礙"], swaps: [[`${SRC}Row.tsx`, "{ghostStart && ghostEnd &&", "{!ghostStart && ghostEnd &&"]] },
  { name: "請求沒有逾時", gates: ["端對端", "隱藏故障"], swaps: [[`${SRC}api.ts`, "AbortSignal.any([init.signal, limit]) : limit", "init.signal : null"], [`${SRC}api.ts`, "  const limit = AbortSignal.timeout(PATIENCE);\n", ""], [`${SRC}api.ts`, "const PATIENCE = 10_000;", ""]] },
  { name: "稽核表的原因寫錯", gates: ["稽核"], swaps: [["AUDIT.md", "陣列索引當 key", "沒有用 useMemo"]] },
  { name: "提示文字說只能用滑鼠", gates: ["端對端", "無障礙"], swaps: [[`${SRC}Board.tsx`, "打開就能改時段，用滑鼠也可以直接拖", "只能用滑鼠拖"]] },
];

/** 要換掉的字必須剛好出現一次，否則就停：沒弄壞卻說「沒抓到」會誤導人。 */
function make(from: string, { name, swaps }: { name: string; swaps: Swap[] }) {
  const work = open(`final/${from}`);
  for (const [file, a, b] of swaps) {
    const f = path.join(work.dir, file), text = fs.readFileSync(f, "utf8"), n = text.split(a).length - 1;
    if (n !== 1) throw new Error(`「${name}」要換掉的字在 ${file} 出現 ${n} 次，應該是 1 次`);
    fs.writeFileSync(f, text.replace(a, () => b));
  }
  return work;
}
process.setMaxListeners(80); // tools/build.ts 每次打包都登記一個清理動作
let wrong = 0;
const only = process.argv.find((a) => a.startsWith("--name="))?.slice(7);
if (process.argv.includes("--blind")) {
  await withBrowser(async (browser) => { for (const v of BLIND) {
    const w = make("solution", v), got = await gate(w.dir, { only: v.gates, browser }), red = [...got].filter(([, r]) => !passed(r)); w.cleanup();
    console.log(`${v.name}：${red.length ? `現在抓得到了（${red.map(([g, r]) => `${g} ${r.bad[0]}`).join("；")}）` : "全綠，沒有抓到"}`);
  } });
  process.exit();
}
const quick = process.argv.includes("--quick"), jobs = BROKEN.filter((v) => (!quick || v.quick) && (!only || v.name.includes(only))), said = new Map<Variant, string>();
await withBrowser(async (browser) => {
  if (!quick && !only) {
    const got = await gate("final/alt", { browser }), red = GATES.filter((g) => !passed(got.get(g)));
    if (red.length) wrong++;
    console.log(red.length ? `被誤擋｜alt：${red.map((g) => `${g} ${got.get(g)?.bad[0]}`).join("；")}` : "全過｜alt：查詢快取、內建拖放、嵌入面板、nonce、React Compiler");
  }
  patience.ms = 3000; // 弄壞的版本一定會等到上限
  const left = [...jobs];
  await Promise.all(Array.from({ length: 3 }, async () => { for (let v = left.shift(); v; v = left.shift()) {
    const w = make(v.from ?? "solution", v);
    try {
      const r = (await gate(w.dir, { only: [v.gate], browser })).get(v.gate), hit = r?.bad.find((b) => v.says.test(b));
      if (!hit) wrong++;
      said.set(v, hit ?? `沒有抓到（${r?.bad[0] ?? "全綠"}）`);
    } finally { w.cleanup(); }
  } }));
});
for (const v of jobs) console.log(`${v.name}\n  ${v.gate}｜${said.get(v)?.slice(0, 130)}`);
console.log(wrong ? `${wrong} 個不如預期` : `${jobs.length} 種壞法都在該紅的那一關變紅`);
process.exitCode = wrong ? 1 : 0;
