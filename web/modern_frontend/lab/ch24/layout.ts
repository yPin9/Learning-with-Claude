// 同一個畫面換語言：量溢出、量預約落在哪個時間、數翻譯檔。
import { buildApp, kb } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const built = await buildApp({ root: "ch24" }), got: Record<string, { over: string[]; hour: string }> = {}, loaded: Record<string, string> = {};
try {
  for (const css of ["tight", "loose"]) for (const lang of ["zh-TW", "de", "ar", "pseudo"]) {
    await stage({ built, open: null }, async ({ page, url }) => {
      const files: string[] = [];
      page.on("request", (r) => { const m = /assets\/(zh-TW|en|de|ar)-/.exec(r.url()); if (m) files.push(m[1]!); }); // 樣式有一組括號
      await page.goto(`${url}/?lang=${lang}&css=${css}`);
      await page.locator(".track i").waitFor();
      const r = await page.evaluate(() => {
        const over = [...document.querySelectorAll<HTMLElement>("button, label, header")].filter((el) => el.scrollWidth > el.clientWidth + 1).map((el) => (el.tagName === "HEADER" ? "整條標題列" : el.innerText.trim()));
        const b = document.querySelector(".track i")!.getBoundingClientRect(), mid = b.left + b.width / 4; // 預約前半段的中央，對到哪個鐘點
        const hour = [...document.querySelectorAll<HTMLElement>("[data-hour]")].find((h) => { const q = h.getBoundingClientRect(); return document.dir === "rtl" ? b.right - b.width / 4 >= q.left && b.right - b.width / 4 <= q.right : mid >= q.left && mid <= q.right; });
        return { over, hour: hour?.dataset.hour ?? "找不到" };
      });
      got[`${css} ${lang}`] = r; loaded[lang] = files.join();
      console.log(`${css} ${lang.padEnd(6)}  溢出 ${r.over.length} 處${r.over.length ? `（${r.over.join("、")}）` : ""}；14:00 的預約畫在 ${r.hour} 點`);
    });
  }
  const size = built.assets.filter((a) => /(zh-TW|en|de|ar)-.*js$/.test(a.name));
  console.log(`\n翻譯檔 ${size.length} 個，每個 gzip 後 ${kb(Math.min(...size.map((a) => a.gzip)))} 到 ${kb(Math.max(...size.map((a) => a.gzip)))}；開德文版時下載：${loaded.de}`);
  check("量測有效：中文版在兩種樣式下都正常", ["tight", "loose"].every((c) => got[`${c} zh-TW`]!.over.length === 0 && got[`${c} zh-TW`]!.hour === "14"));
  check("照中文量出來的寬度，德文與假翻譯都溢出", got["tight de"]!.over.length > 0 && got["tight pseudo"]!.over.length > 0);
  check("改成由內容決定後，全部不溢出", ["de", "ar", "pseudo"].every((l) => got[`loose ${l}`]!.over.length === 0));
  check("寫死 left，阿拉伯文版的預約畫錯時間；邏輯屬性是對的", got["tight ar"]!.hour !== "14" && got["loose ar"]!.hour === "14", got["tight ar"]!.hour);
  check("一次只下載一種語言", size.length === 4 && loaded.de === "de");
} finally { built.cleanup(); }
finish();
