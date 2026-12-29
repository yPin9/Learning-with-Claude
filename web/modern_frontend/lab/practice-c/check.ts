// 檢查器。用法：node practice-c/check.ts <你的目錄>，或 node practice-c/check.ts --impl react
import path from "node:path";
import { pathToFileURL } from "node:url";
import { check, finish } from "../tools/check.ts";
import { TESTS, type Api } from "./tests.ts";

export async function load(target: string): Promise<Api> {
  if (target !== "react") return (await import(pathToFileURL(path.resolve(target, "react.ts")).href)) as Api;
  process.env.NODE_ENV = "production"; // React 在載入時依它選版本，所以要先設好再 import
  const [react, dom, runtime] = await Promise.all([import("react"), import("react-dom/client"), import("react/jsx-runtime")]);
  return { ...react, createRoot: dom.createRoot, jsx: runtime.jsx } as unknown as Api; // 型別比較嚴，行為由下面的測試確認
}

if (import.meta.main) {
  const args = process.argv.slice(2).filter((a) => a !== "--impl");
  if (args.length !== 1) { console.error("用法：node practice-c/check.ts <目錄>｜--impl react"); process.exit(2); }

  const api = await load(args[0]!), uncaught: string[] = [];
  process.on("uncaughtException", (e) => uncaught.push(e.message)); // 迷你版的例外可能丟在微任務裡，接不到就會整個停掉
  process.on("unhandledRejection", (e) => uncaught.push(e instanceof Error ? e.message : String(e)));

  for (const [name, run] of TESTS) {
    uncaught.length = 0;
    let failure = "";
    try { await run(api); } catch (e) { failure = (e as Error).message.split("\n")[0] ?? ""; } // assert 丟的一定是 Error
    failure ||= uncaught[0] ?? "";
    check(name, failure === "", failure.slice(0, 220));
  }
  finish();
  process.exit(); // 弄壞的版本可能還有排不完的工作
}
