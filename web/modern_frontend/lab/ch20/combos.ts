// 把每一種 props 組合都畫一次：有幾種畫面、幾種關不掉、幾種沒有名稱。
import { loadServer } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import type { Flags } from "./src/OldDialog.tsx";

const { oldHtml, newHtml } = await loadServer<typeof import("./src/server.tsx")>("src/server.tsx", { root: "ch20" });
const NAMES = ["open", "danger", "wide", "fullscreen", "loading", "scrollable", "showHeader", "showTitle", "showCloseButton", "showFooter", "showCancel", "showConfirm", "closeOnEsc", "closeOnBackdrop"] as const satisfies readonly (keyof Flags)[];

/** 使用者有沒有辦法離開：關閉鈕、保留鈕，或瀏覽器提供的 Esc／點外面。 */
const stuck = (html: string) => !/aria-label="關閉"|>保留</.test(html) && html.includes('closedby="none"');
const nameless = (html: string) => !(/aria-labelledby="([^"]+)"/.exec(html)?.[1] && /<h2 id=/.test(html));
function report(label: string, all: string[]): { total: number; kinds: number; stuck: number; nameless: number } {
  const shown = all.filter(Boolean);
  if (!shown.length) throw new Error("一種都沒有畫出來");
  const r = { total: all.length, kinds: new Set(shown).size, stuck: shown.filter(stuck).length, nameless: shown.filter(nameless).length };
  console.log(`${label}：${r.total} 種組合，打開的有 ${shown.length} 種，畫出 ${r.kinds} 種不同的結果\n  沒有辦法關掉 ${r.stuck} 種，報讀軟體唸不出名稱 ${r.nameless} 種`);
  return r;
}
const old = report(`${NAMES.length} 個布林`, Array.from({ length: 2 ** NAMES.length }, (_, bits) =>
  oldHtml(Object.fromEntries(NAMES.map((n, i) => [n, Boolean(bits >> i & 1)])) as Flags))); // NAMES 列出 Flags 的每一個鍵，下一行檢查數量
const next = report("改寫後", (["normal", "wide", "full"] as const).flatMap((s) => (["anywhere", "esc", "buttons"] as const).map((d) => newHtml(s, d))));
check("舊版有關不掉的、有沒名稱的", old.total === 16384 && old.stuck > 0 && old.nameless > 0);
check("舊版的組合遠多於真正的畫面", old.kinds < old.total / 10, `${old.kinds} 種`);
check("新版每一種都關得掉、有名稱、而且真的不同", next.stuck === 0 && next.nameless === 0 && next.kinds === next.total);
finish();
