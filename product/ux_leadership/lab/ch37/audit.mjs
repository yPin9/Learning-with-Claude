// 把前面章節的檢查工具一起跑在三份示範頁上，對照作者事先埋好的缺陷，看抓到什麼、漏掉什麼。
// 用法：node ch37/audit.mjs　　最後再加上 facts.mjs 這條新規則，看漏掉的少了幾個。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFile } from "node:child_process";
import { createRequire } from "node:module";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const HERE = import.meta.dirname, LAB = path.dirname(HERE);
const defects = JSON.parse(fs.readFileSync(path.join(HERE, "defects.json"), "utf8"));
const PAGES = { a: ["book.html", "自由發揮的訂房頁"], b: ["book.html", "照現有程式改的訂房頁"], c: ["upgrade.html", "方案頁"] };
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch37-"));
// 檢查工具失敗時 exit 1 是正常的；沒有輸出才是真的壞了
const tool = (script, ...args) => new Promise((ok, no) => execFile("node", [script, ...args], { cwd: LAB }, (e, out, err) => (out ? ok(out.split("\n")) : no(new Error(`${script}：${err}`)))));
const COLOR = /#[0-9a-f]{3,8}\b|\b(?:rgb|hsl)a?\([^)]*\)/gi; // 與 ch29/scan.mjs 相同的算法
const browser = await chromium.launch();

async function rendered(dir, file) { // axe 與假控制項要看實際畫面
  const srv = await start({ publicDir: dir, latency: 0 }), page = await browser.newPage();
  await page.goto(`${srv.url}/${file}`, { waitUntil: "networkidle" });
  await page.addScriptTag({ path: createRequire(import.meta.url).resolve("axe-core") });
  const r = await page.evaluate(async () => {
    const { violations, incomplete } = await window.axe.run(), flat = (xs) => xs.flatMap((v) => v.nodes.map((n) => `${v.id} ${n.target.join(" ")}`));
    const fake = [...document.querySelectorAll("body *")].filter((e) => getComputedStyle(e).cursor === "pointer" && !e.closest("a, button, input, select, textarea, label, [tabindex]"));
    return { axe: flat(violations), unsure: flat(incomplete), fake: fake.map((e) => `假控制項 #${e.id}`) };
  });
  await page.close(); await srv.close();
  return r;
}

async function inspect(k, file) {
  const dir = path.join(tmp, k), own = path.join(HERE, "pages", k);
  fs.cpSync(path.join(LAB, "ch13/public"), dir, { recursive: true }); // 底是 Ch 13 的 v2，再蓋上示範頁
  fs.cpSync(own, dir, { recursive: true });
  const [r, behave, words, dark, facts] = await Promise.all([
    rendered(dir, file),
    file === "book.html" ? tool("ch12/verify.mjs", "--public", dir) : [],
    tool("ch13/lint_words.mjs", "--public", dir),
    tool("ch20/lint.mjs", "--render", path.join(dir, file)),
    tool("ch37/facts.mjs", "--public", dir),
  ]);
  const colors = fs.readdirSync(own).flatMap((f) => fs.readFileSync(path.join(own, f), "utf8").match(COLOR) ?? []);
  const hits = {
    "axe": r.axe,
    "行為 ch12": behave.filter((l) => l.startsWith("  沒過") && !l.includes("axe")),
    "用詞 ch13": words.filter((l) => l.startsWith("  「")),
    "黑暗模式 ch20": dark.filter((l) => l.startsWith("error")),
    "設計系統 ch29": [...r.fake, ...(colors.length ? [`寫死的顏色 ${colors.length} 處`] : [])],
  };
  return { k, hits, unsure: r.unsure, facts: facts.filter((l) => l.startsWith("  不符")) };
}

const missed = [], results = await Promise.all(Object.entries(PAGES).map(([k, [file]]) => inspect(k, file)));
for (const { k, hits, unsure } of results) {
  const mine = defects.filter((d) => d.page === k);
  console.log(`[${k.toUpperCase()} ${PAGES[k][1]}] ${Object.entries(hits).map(([n, x]) => `${n}：${x.length}`).join("、")}`);
  for (const d of mine) {
    const by = Object.entries(hits).filter(([, xs]) => xs.some((x) => new RegExp(d.signal).test(x))).map(([n]) => n);
    const maybe = unsure.some((x) => new RegExp(d.signal).test(x));
    if (!by.length) missed.push(d);
    console.log(`  ${by.length ? "抓到" : "漏掉"}  ${d.id} ${d.kind}｜${d.what}${by.length ? `｜${by.join("、")}` : maybe ? "｜axe 標成無法判定" : ""}`);
  }
  const extra = Object.values(hits).flat().filter((x) => !mine.some((d) => new RegExp(d.signal).test(x)));
  for (const x of extra) console.log(`  另有  ${x.trim()}`);
}
const kinds = [...new Set(defects.map((d) => d.kind))];
console.log(`[小計] ${defects.length} 個缺陷，漏掉 ${missed.length} 個。按種類（漏掉/全部）：${kinds.map((x) => `${x} ${missed.filter((d) => d.kind === x).length}/${defects.filter((d) => d.kind === x).length}`).join("、")}`);
const fixed = missed.filter((d) => results.find((r) => r.k === d.page).facts.some((x) => new RegExp(d.signal).test(x)));
console.log(`[加上 facts.mjs] 再抓到 ${fixed.map((d) => d.id).join("、")}，仍漏掉 ${missed.filter((d) => !fixed.includes(d)).map((d) => d.id).join("、")}`);
await browser.close();
fs.rmSync(tmp, { recursive: true });
