// 同一個套件名稱，實際拿到哪個檔案？以及拿到兩份會怎樣。
import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as viaImport from "@tanstack/react-query";
import * as reactImport from "react";

const require = createRequire(import.meta.url);
const root = path.resolve(import.meta.dirname, "../node_modules");
const rel = (f: string) => path.relative(root, f);
for (const name of ["@tanstack/react-query", "react"]) {
  console.log(`${name}\n    import  → ${rel(fileURLToPath(import.meta.resolve(name)))}\n    require → ${rel(require.resolve(name))}`);
}
const server = spawnSync(process.execPath, ["--conditions=react-server", "-p", 'require.resolve("react")'], { cwd: import.meta.dirname, encoding: "utf8" });
console.log(`    加上 react-server 條件 → ${rel(server.stdout.trim())}`);

const viaRequire = require("@tanstack/react-query") as typeof viaImport;
const client = new viaRequire.QueryClient();
console.log(`兩份 QueryClient 是同一個類別嗎：${viaImport.QueryClient === viaRequire.QueryClient}；instanceof：${client instanceof viaImport.QueryClient}`);
console.log(`兩邊的 react 是同一份嗎：${reactImport.useState === (require("react") as typeof reactImport).useState}`);
try { require.resolve("zod/index.js"); console.log("找到了"); } catch (e) { console.log(`zod/index.js：${(e as NodeJS.ErrnoException).code}`); }
