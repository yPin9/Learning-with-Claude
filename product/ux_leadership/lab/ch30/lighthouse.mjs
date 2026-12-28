// 跑一次 Lighthouse，再打開它的追蹤紀錄，看它算進哪些位移。用法：node ch30/lighthouse.mjs DIR [其他 Lighthouse 參數]
import { execFile } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { promisify } from "node:util";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const [dir, ...extra] = process.argv.slice(2);
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch30-lh-"));
const srv = await start({ publicDir: path.resolve(dir) });
try {
  await promisify(execFile)("npx", ["lighthouse", `${srv.url}/rooms.html`, "--quiet", "--save-assets", "--only-categories=performance", "--chrome-flags=--headless=new", "--output=json", `--output-path=${tmp}/r.json`, ...extra],
    { env: { ...process.env, CHROME_PATH: chromium.executablePath() } });
  const r = JSON.parse(fs.readFileSync(`${tmp}/r.json`));
  console.log(`效能分數 ${Math.round(r.categories.performance.score * 100)}（${r.configSettings.formFactor}，每項權重×單項分數）`);
  for (const { id, weight } of r.categories.performance.auditRefs.filter((a) => a.weight)) console.log(`  ${id.padEnd(26)} ${r.audits[id].displayValue.replace(/\u00a0/g, " ").padEnd(7)} ${weight}% × ${Math.round(r.audits[id].score * 100)}`);
  console.log(`  報告裡的 INP：${r.audits["interaction-to-next-paint"]?.displayValue ?? "沒有這一項"}`);
  const trace = JSON.parse(fs.readFileSync(path.join(tmp, fs.readdirSync(tmp).find((f) => f.endsWith(".trace.json"))))).traceEvents;
  const t0 = r.audits.metrics.details.items[0].observedNavigationStartTs;
  console.log("追蹤紀錄裡的版面位移");
  for (const e of trace.filter((e) => e.name === "LayoutShift")) console.log(`  ${((e.ts - t0) / 1e6).toFixed(1)} 秒，移動最遠 ${Math.round(e.args.data.frame_max_distance)} px，had_recent_input＝${e.args.data.had_recent_input}`);
} finally {
  await srv.close();
  fs.rmSync(tmp, { recursive: true, force: true });
}
