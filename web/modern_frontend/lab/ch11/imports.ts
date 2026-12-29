// 只匯入型別的那一行，經過 tsc、Vite、Node 之後還剩什麼？
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { build, transformWithOxc } from "vite";
import { HERE, tsc } from "./run-tsc.ts";

const out = fs.mkdtempSync(path.join(os.tmpdir(), "fe11-"));
const FLAGS = ["--ignoreConfig", "--module", "esnext", "--moduleResolution", "bundler", "--rewriteRelativeImportExtensions", "--types", "node", "--outDir", out];
const firstLine = (code: string): string => { const l = code.trim().split("\n")[0] ?? ""; return /^(import|export) .*from|^import /.test(l) ? l : "（整行消失）"; };
const file = (name: string) => path.join(HERE, "imports", name);

try {
  for (const name of ["plain.ts", "inline.ts", "typeonly.ts"]) {
    console.log(fs.readFileSync(file(name), "utf8").split("\n")[0]);
    for (const on of [false, true]) {
      const { errors } = tsc("imports", [...FLAGS, "--verbatimModuleSyntax", String(on), name]);
      const js = firstLine(fs.readFileSync(path.join(out, name.replace(".ts", ".js")), "utf8"));
      console.log(`  tsc，verbatimModuleSyntax ${on ? "開" : "關"}  ${js}${errors[0] ? `\n    ${errors[0]}` : ""}`);
    }
    const oxc = await transformWithOxc(fs.readFileSync(file(name), "utf8"), name, { typescript: { onlyRemoveTypeImports: true } });
    console.log(`  Vite（照字面保留）            ${firstLine(oxc.code)}`);
    const node = spawnSync(process.execPath, [file(name)], { encoding: "utf8" });
    console.log(`  Node 執行                     ${node.status === 0 ? node.stdout.trim().replaceAll("\n", "，") : node.stderr.split("\n").find((l) => /Error/.test(l))}`);
  }
  console.log(fs.readFileSync(file("index.ts"), "utf8").trim());
  const once = async (): Promise<string> => {
    try { await build({ configFile: false, logLevel: "silent", build: { write: false, rolldownOptions: { input: file("entry.ts") } } }); return "打包成功"; }
    catch (e) { return /\[MISSING_EXPORT\].*/.exec((e as Error).message)?.[0] ?? String(e); } // 打包失敗丟的是 Error
  };
  console.log(`  tsc，兩個選項都關    ${tsc("imports", [...FLAGS, "index.ts"]).errors[0] ?? `沒有錯誤，輸出 ${firstLine(fs.readFileSync(path.join(out, "index.js"), "utf8"))}`}`);
  console.log(`  tsc，isolatedModules  ${tsc("imports", [...FLAGS, "--isolatedModules", "index.ts"]).errors[0] ?? "沒有錯誤"}`);
  console.log(`  Vite 打包             ${await once()}`);
} finally { fs.rmSync(out, { recursive: true, force: true }); }
