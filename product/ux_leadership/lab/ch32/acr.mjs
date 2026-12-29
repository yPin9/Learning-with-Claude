// 讀符合性清單：我們能說什麼、憑什麼說、還有哪些不知道。用法：node ch32/acr.mjs
import fs from "node:fs";
const [head, ...lines] = fs.readFileSync(new URL("./acr.csv", import.meta.url), "utf8").trim().split("\n");
const keys = head.split(",");
export const rows = lines.map((l) => { const c = l.split(","); if (c.length !== keys.length) throw new Error(`欄數不對：${l}`); return Object.fromEntries(keys.map((k, i) => [k, c[i]])); });

if (import.meta.main) {
  const count = (f) => rows.filter(f).length;
  console.log(`WCAG 2.2 的 A 級 ${count((r) => r.level === "A")} 條、AA 級 ${count((r) => r.level === "AA")} 條，共 ${rows.length} 條`);
  for (const s of ["符合", "部分符合", "不符合", "不適用", "未評估"]) {
    const hit = rows.filter((r) => r.status === s);
    console.log(`  ${s} ${hit.length}${["符合", "不適用"].includes(s) ? "" : `：${hit.map((r) => `${r.sc} ${r.name}`).join("、")}`}`);
  }
  const ok = rows.filter((r) => r.status === "符合"), by = (f) => ok.filter((r) => f(r.by)).length;
  console.log(`「符合」的 ${ok.length} 條憑什麼：只靠 axe ${by((b) => b === "axe")}、有腳本 ${by((b) => b.includes("腳本"))}、要人看過 ${by((b) => b.includes("人工"))}`);
}
