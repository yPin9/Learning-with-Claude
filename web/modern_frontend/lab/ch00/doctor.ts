// 環境檢查。每一項都真的動手做一次，不只看版本號。
import fs from "node:fs";
import path from "node:path";
import { check, finish } from "../tools/check.ts";
import { LAB } from "../tools/build.ts";
import { stage } from "../tools/stage.ts";
import { typecheck } from "../tools/typecheck.ts";

const read = (f: string) => JSON.parse(fs.readFileSync(path.join(LAB, f), "utf8"));
const lock = read("package-lock.json").packages as Record<string, { version?: string; hasInstallScript?: boolean }>;
const wanted = { ...read("package.json").dependencies, ...read("package.json").devDependencies } as Record<string, string>;

const [major = 0] = process.versions.node.split(".").map(Number);
check("Node 版本", major >= 26, `v${process.versions.node}`);

const wrong = Object.keys(wanted).filter((n) => {
  const file = path.join(LAB, "node_modules", n, "package.json");
  return !fs.existsSync(file) || JSON.parse(fs.readFileSync(file, "utf8")).version !== lock[`node_modules/${n}`]?.version;
});
check("套件與鎖定檔一致", wrong.length === 0, wrong.length ? `不一致：${wrong.join("、")}` : `直接相依 ${Object.keys(wanted).length} 個，連同間接相依共 ${Object.keys(lock).length - 1} 筆`);

const ok = typecheck();
check("排程板通過型別檢查", ok.ok, ok.output.split("\n")[0]);
const bad = typecheck(["ch00/broken"]);
check("弄壞一處，型別檢查會抓到", !bad.ok, bad.output.split("\n")[0]);

await stage({}, async ({ page, browser, errors }) => {
  await page.locator('[data-id="5"]').first().waitFor();
  check("瀏覽器打得開排程板", errors.length === 0, `Chromium ${browser.version().split(".")[0]}，看得到「${await page.locator('.block[data-id="5"]').innerText()}」`);
});
finish();
