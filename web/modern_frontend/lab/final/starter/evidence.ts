// 每一條稽核的證據。編號和 AUDIT.md 相同；在 v1 上 bad 要是 true，修好之後要是 false。
import type { Evidence } from "../contract.ts";

export const EVIDENCE: Record<string, Evidence> = {
  // A01: {
  //   title: "使用者看到的現象",
  //   opts: { open: "/?date=2026-12-03" },  // 可省略；server、init、context 看 tools/repro.ts
  //   async run({ page }) {
  //     const seen = await page.locator(".block").count();
  //     return { bad: seen === 0, detail: `看到 ${seen} 筆` };  // detail 要寫量到的東西
  //   },
  // },
};
