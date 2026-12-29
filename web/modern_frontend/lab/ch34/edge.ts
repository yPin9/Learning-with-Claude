// 把模組攤平會撞到的三件事：同名、遮蔽、循環。
import path from "node:path";
import { LAB } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { hoist, wrap } from "./mini/emit.ts";
import { graph } from "./mini/graph.ts";

/** 執行一段打包後的程式，回傳最後一個運算式的值或錯誤。 */
function run(code: string, last: string): string {
  try { return String(new Function(`${code}\nreturn ${last};`)()); } catch (e) { return String(e); }
}

const page = graph(path.join(LAB, "ch34/page/src"), "main.ts");
const glued = page.map((m) => m.cuts.toReversed().reduce((code, c) => code.slice(0, c.start) + code.slice(c.end), m.code)).join("\n");
const clash = await import(`data:text/javascript;charset=utf-8,${encodeURIComponent(glued)}`).then(() => "沒有錯", String);
console.log(`拿掉 import、export 直接接起來：${clash}`);
check("同名會撞在一起", clash.startsWith("SyntaxError"));

const trap = graph(path.join(LAB, "ch34/trap"), "main.ts"), blind = trap.map((m) => ({ ...m, inner: new Set<string>() }));
const naive = run(hoist(blind).code, 'show("Taipei")'), careful = run(hoist(trap).code, 'show("Taipei")');
console.log(`\n改名時沒看函式裡的名字：${naive}\n${hoist(blind).code.trim().split("\n").at(-1)}`);
console.log(`避開之後：${careful}\n${hoist(trap).code.trim().split("\n").at(-1)}`);
check("改名要避開區域變數", naive.startsWith("TypeError") && careful === "Taipei：09:00 起有空");

const cycle = (entry: string) => graph(path.join(LAB, "ch05/cycle"), entry);
console.log("\nCh 5 的循環匯入，換入口檔：");
const results = ["room-eager.js", "booking-eager.js"].map((entry) => {
  const flat = run(hoist(cycle(entry)).code, "sample()");
  console.log(`  從 ${entry} 進來：${flat}`);
  return flat;
});
check("循環會不會壞，仍由入口決定", results[0]!.startsWith("ReferenceError") && !results[1]!.includes("Error"));
const wrapped = run(wrap(cycle("room-eager.js")).code, "0");
check("包函式的版本壞在同一個地方", wrapped === results[0], wrapped);
finish();
