import { createRoot } from "react-dom/client";
import { Cached } from "./Cached.tsx";
import { ErrorBoundary } from "./ErrorBoundary.tsx";
import { note } from "./log.ts";
import { CASES } from "./Throw.tsx";

const name = new URLSearchParams(location.search).get("case") ?? "";
const Case = name === "cached" ? Cached : CASES[name]!; // 網址由腳本產生，寫錯會直接丟例外
const root = document.getElementById("root")!; // index.html 裡一定有 #root

// 三個回呼：接住的、沒接住的、React 自己補救回來的。
const report = (kind: string) => (e: unknown) => note(`${kind}：${e instanceof Error ? e.message : String(e)}`);
createRoot(root, { onCaughtError: report("onCaughtError"), onUncaughtError: report("onUncaughtError"), onRecoverableError: report("onRecoverableError") })
  .render(<ErrorBoundary name="這一塊" {...(name === "self" && { fallback: () => { throw new Error("後備畫面也壞了"); } })}><Case /></ErrorBoundary>);
addEventListener("error", (e) => note(`window error：${e.message.replace("Uncaught Error: ", "")}`));
addEventListener("unhandledrejection", (e) => note(`unhandledrejection：${(e.reason as Error).message}`)); // 本頁只會用 Error 拒絕
