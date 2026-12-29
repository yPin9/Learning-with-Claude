// 把幾段字串當成網站檔案，開後端與瀏覽器，用完全部收掉。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import type { Browser } from "@playwright/test";
import { start } from "../server/api.ts";
import { withBrowser } from "../tools/stage.ts";

export async function serve(files: Record<string, string>, fn: (browser: Browser, url: string) => Promise<void>): Promise<void> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ch02-"));
  for (const [name, text] of Object.entries(files)) fs.writeFileSync(path.join(dir, name), text);
  const server = await start({ publicDir: dir });
  try { await withBrowser((b) => fn(b, server.url)); } finally {
    await server.close();
    fs.rmSync(dir, { recursive: true, force: true });
  }
}
