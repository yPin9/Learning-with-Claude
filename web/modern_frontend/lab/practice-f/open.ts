// 載入某個目錄的 site.ts。
import "../ch31/env.ts";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import type { Context, Open, Site } from "./contract.ts";

export function siteDir(dir: string | undefined): string {
  const full = path.resolve(dir ?? "practice-f/my-site");
  if (fs.existsSync(path.join(full, "site.ts"))) return full;
  console.error(`找不到 ${path.join(dir ?? "practice-f/my-site", "site.ts")}。先執行：cp -R practice-f/starter practice-f/my-site`);
  process.exit(2);
}
export async function openSite(dir: string | undefined, context: Context): Promise<Site> {
  const module = (await import(pathToFileURL(path.join(siteDir(dir), "site.ts")).href)) as { open?: Open };
  if (typeof module.open !== "function") throw new Error("site.ts 沒有匯出 open");
  return module.open(context);
}
