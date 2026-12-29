// 預算這道關卡有沒有牙齒：該紅的要紅，量不到也要紅。
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { buildApp, LAB, type Built } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";

const run = (...args: string[]) => {
  const r = spawnSync(process.execPath, [path.join(LAB, "ch35/budget.ts"), ...args], { encoding: "utf8" });
  return { code: r.status, out: (r.stdout + r.stderr).trim().replace(/-[\w-]{8}\.js/g, "-….js").replace(/[\w/.-]*felab-[\w-]+(\/dist)?/g, "目錄") };
};
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "felab-35-")), warned: string[] = [];
const keep = (m: string) => { warned.push(m); };
const logger = { info() {}, warn: keep, warnOnce: keep, error: keep, clearScreen() {}, hasErrorLogged: () => false, hasWarned: false };
const v1 = await buildApp(), split = await buildApp({ overlays: ["ch35/app"] });
const oops = await buildApp({ overlays: ["ch35/app", "ch35/oops"], config: { logLevel: "warn", customLogger: logger } });
const all: Built[] = [v1, split, oops];
try {
  const word = ["--forbid", "會議室使用率"];
  const show = (name: string, want: number, ...args: string[]) => {
    const r = run(...args);
    console.log(`${name}（結束碼 ${r.code}）\n  ${r.out.replaceAll("\n", "\n  ")}`);
    return r.code === want;
  };
  check("v1 超過", show("v1，上限 75", 1, v1.dir, "--initial", "75", ...word));
  check("切開之後在預算內", show("切出報表，上限 75", 0, split.dir, "--initial", "75", ...word));
  check("被人不小心接回來，會擋下", show("多匯入一個常數，上限 75", 1, oops.dir, "--initial", "75", ...word));
  console.log(`  打包時只有一行警告：${/\[INEFFECTIVE_DYNAMIC_IMPORT\]/.exec(warned.join(""))?.[0]}`);
  check("上限訂太鬆，什麼都擋不到", show("v1，上限 100", 0, v1.dir, "--initial", "100"));

  const empty = path.join(tmp, "empty"), blank = path.join(tmp, "blank"), lost = path.join(tmp, "lost");
  for (const d of [empty, blank, lost]) fs.mkdirSync(d);
  fs.writeFileSync(path.join(blank, "index.html"), "<!doctype html><title>沒有程式</title>");
  fs.writeFileSync(path.join(lost, "index.html"), '<script type="module" src="/assets/gone.js"></script>');
  const bad = [["空目錄", empty, "--initial", "75"], ["HTML 沒有程式", blank, "--initial", "75"], ["HTML 指到不存在的檔", lost, "--initial", "75"], ["沒給上限", split.dir], ["上限不是數字", split.dir, "--initial", "七十五"]].map(([name, ...args]) => {
    const r = run(...args);
    console.log(`${name}：${r.out}`);
    return r.code;
  });
  check("量不到一律算失敗", bad.every((c) => c === 1));
} finally { for (const b of all) b.cleanup(); fs.rmSync(tmp, { recursive: true, force: true }); }
finish();
