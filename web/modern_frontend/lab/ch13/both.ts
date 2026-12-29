// 把同一份頁面各打包一次：迷你版，與疊上 real/ 之後的真 React。
import { buildApp, type Built } from "../tools/build.ts";
import { stage, type Stage } from "../tools/stage.ts";

export const NAMES = ["迷你版", "真的 React"] as const;

/** 依序在兩個版本上跑同一個函式，回傳 [迷你版的結果, 真 React 的結果]。兩邊要跑的路徑不同時，給 real。 */
export async function both<T>(root: string, paths: string[], run: (s: Stage, path: string) => Promise<T>, init = "", real = paths): Promise<[T[], T[]]> {
  const out: [T[], T[]] = [[], []];
  for (const [i, overlays] of [[], [`${root}/real`]].entries()) {
    const built: Built = await buildApp({ root, overlays, react: { jsxImportSource: "/mini" } });
    try {
      await stage({ built, init, open: null }, async (s) => {
        for (const path of i ? real : paths) {
          await s.page.goto(s.url + path);
          await s.page.locator("#root *").first().waitFor();
          out[i]!.push(await run(s, path)); // i 只會是 0 或 1
          if (s.errors.length) throw new Error(`${NAMES[i]} ${path}：${s.errors.join("\n")}`);
        }
      });
    } finally { built.cleanup(); }
  }
  return out;
}
