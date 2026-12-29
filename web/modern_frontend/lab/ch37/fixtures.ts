// 每個測試自己的後端、自己的資料、固定的「現在」。
import { test as base } from "@playwright/test";
import { start, type Options, type Running } from "../server/api.ts";

type Fixtures = { backend: Omit<Options, "publicDir">; now: string | null; server: Running };

export const test = base.extend<Fixtures>({
  backend: [{}, { option: true }], // 測試用 test.use({ backend: … }) 指定延遲、種子、故障
  now: ["2026-12-02T14:05:00+08:00", { option: true }],
  server: async ({ backend }, provide) => {
    const server = await start({ ...backend, publicDir: process.env.APP_DIR! }); // global-setup 一定設好了
    await provide(server);
    await server.close();
  },
  baseURL: async ({ server }, provide) => provide(server.url),
  page: async ({ page, now }, provide) => {
    if (now) await page.clock.setFixedTime(now);
    await provide(page);
  },
});
export { expect } from "@playwright/test";
