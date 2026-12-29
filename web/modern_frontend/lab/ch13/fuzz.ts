// 先測正常的版本，再逐一弄壞五處，確認這個測試抓得到。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { check, finish } from "../tools/check.ts";
import { createRoot } from "./mini/react.ts";
import { firstWrong } from "./random.ts";

const good = firstWrong(createRoot);
check("連續更新 3000 棵隨機的樹，HTML 都正確", good.wrong === 0 && good.changed > 2400, `其中 ${good.changed} 次畫面有變`);

const BREAKS: [name: string, from: string, to: string][] = [
  ["型別不同也沿用", "found?.type === element.type ? found : null", "found ?? null"],
  ["忘記移除舊節點", "inst.gone.forEach(remove);", ""],
  ["從不搬動", "old && old.index >= last", "old"],
  ["由左往右插入", ".toReversed()", ""],
  ["搬元件時沒有帶著子孫", "moving || inst.move", "inst.move"],
];
const source = fs.readFileSync(path.join(import.meta.dirname, "mini/react.ts"), "utf8");
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ch13-"));
try {
  for (const [i, [name, from, to]] of BREAKS.entries()) {
    if (!source.includes(from)) throw new Error(`原始碼裡找不到「${from}」，這次弄壞無效`);
    const file = path.join(dir, `broken${i}.ts`);
    fs.writeFileSync(file, source.replace(from, to));
    const broken = (await import(pathToFileURL(file).href)) as { createRoot: typeof createRoot };
    const { wrong } = firstWrong(broken.createRoot);
    check(`弄壞：${name}`, wrong > 0, wrong ? `第 ${wrong} 棵就被抓到` : "沒有被抓到");
  }
} finally { fs.rmSync(dir, { recursive: true, force: true }); }
finish();
