// 一次搭好舞台：打包 → 開假後端 → 開瀏覽器 → 跑你的函式 → 全部收乾淨。
import { chromium, type Browser, type BrowserContextOptions, type Page } from "@playwright/test";
import { start, type Options, type Running } from "../server/api.ts";
import { buildApp, type BuildOptions, type Built } from "./build.ts";

export type Stage = { page: Page; browser: Browser; server: Running; built: Built; url: string; errors: string[] };
export type StageOptions = BuildOptions & {
  server?: Omit<Options, "publicDir">;
  context?: BrowserContextOptions;
  /** 進站路徑；給 null 就不自動開頁。 */
  open?: string | null;
  /** 在任何頁面程式之前執行（例如放好 __probe）。 */
  init?: string;
  /** 重用已經打包好的結果，省一次建置。 */
  built?: Built;
};

export async function withBrowser<T>(fn: (b: Browser) => Promise<T>): Promise<T> {
  const browser = await chromium.launch();
  try { return await fn(browser); } finally { await browser.close(); }
}

export async function stage<T>(opts: StageOptions, fn: (s: Stage) => Promise<T>): Promise<T> {
  const built = opts.built ?? (await buildApp(opts));
  const server = await start({ ...opts.server, publicDir: built.dir });
  try {
    return await withBrowser(async (browser) => {
      const context = await browser.newContext({ locale: "zh-TW", timezoneId: "Asia/Taipei", viewport: { width: 1280, height: 800 }, ...opts.context });
      context.setDefaultTimeout(8000);
      const page = await context.newPage(), errors: string[] = [];
      page.on("pageerror", (e) => errors.push(e.message));
      page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource/.test(m.text())) errors.push(m.text()); });
      if (opts.init) await page.addInitScript(opts.init);
      if (opts.open !== null) await page.goto(server.url + (opts.open ?? "/"), { waitUntil: "load" });
      return await fn({ page, browser, server, built, url: server.url, errors });
    });
  } finally {
    await server.close();
    if (!opts.built) built.cleanup();
  }
}
