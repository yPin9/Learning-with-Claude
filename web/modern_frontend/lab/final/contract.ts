// 你和關卡之間的約定。關卡只認得這裡寫的東西，不看你用什麼做。
import type { PluginOption } from "vite";
import type { Maps } from "../ch42/receive.ts";
import type { Options } from "../server/api.ts";
import type { CASES } from "../tools/repro.ts";

/** root 是 app 的目錄（相對於 lab）。plugins 是關卡塞進來的，用來故意弄壞一個元件，要一起交給 Vite。 */
export type Order = { root: string; plugins?: PluginOption[] };
export type Release = {
  dir: string; // 要部署的檔案。裡面不能有 .map
  version: string; // 也要寫進頁面，錯誤回報才知道自己是哪一版
  maps: Maps; // 收走的 source map
  csp: (nonce: string) => string; // 政策。用雜湊時不理會參數；用 nonce 時，HTML 裡寫 __NONCE__
  handler?: Options["handler"]; // 只有選伺服器渲染才需要
  cleanup: () => void;
};
export type MakeRelease = (order: Order) => Promise<Release>;

/** 證據：打開頁面、操作、回傳 { bad, detail }。在 v1 上 bad 要是 true。形狀和 tools/repro.ts 相同。 */
export type Evidence = (typeof CASES)[string];

/** lint 的例外。每一條都要寫原因，而且只對列出來的檔案有效。 */
export type Exception = { rule: string; files: string[]; why: string };
