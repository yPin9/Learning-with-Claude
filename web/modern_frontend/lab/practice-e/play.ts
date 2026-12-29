// 自己動手玩：改檔後即時更新，另外可以在這個終端機打字製造狀況。用法：node practice-e/play.ts practice-e/my-board
import path from "node:path";
import readline from "node:readline";
import react from "@vitejs/plugin-react";
import { createServer } from "vite";
import { LAB } from "../tools/build.ts";
import { rootOf } from "./board.ts";
import { Backend, pause } from "./fault.ts";

const { root } = rootOf(process.argv[2]), b = await Backend.open(".", "normal");
const vite = await createServer({
  root: path.join(LAB, root), configFile: false, plugins: [react()], clearScreen: false, cacheDir: path.join(LAB, "node_modules/.vite-practice-e"),
  server: { host: "127.0.0.1", port: 5175, proxy: { "/api": b.server.url }, fs: { allow: [LAB] } },
});
await vite.listen();
const COMMANDS: Record<string, [string, () => unknown]> = {
  drop: ["斷線 8 秒", async () => { b.down = true; b.server.dropLive(); await pause(8000); b.down = false; }],
  book: ["阿哲在 12/2 訂一筆（重複打會失敗，因為時段被佔了）", () => b.book("2026-12-02", "17:00")],
  edit: ["另一台電腦把 12/3 的「客戶簡報」改成 15:00 開始", () => b.change(2, { start: "15:00" })],
  slow: ["從現在起扣住所有讀取，打 go 才放行", () => b.hold("GET")],
  lost: ["從現在起，取消都會成功，但回應弄丟", () => b.hold("DELETE", "去程", "lost")],
  fail: ["從現在起，取消都會失敗（500）", () => b.hold("DELETE", "去程", 500)],
  go: ["恢復正常", () => { b.free("GET"); b.free("DELETE"); b.flush(); }],
};
console.log(`排程板：${vite.resolvedUrls?.local[0]}（Ctrl-C 結束）\n${Object.entries(COMMANDS).map(([k, [what]]) => `  ${k}  ${what}`).join("\n")}`);
readline.createInterface({ input: process.stdin }).on("line", async (line) => {
  const c = COMMANDS[line.trim()];
  if (!c) return console.log(`沒有這個指令。可以用：${Object.keys(COMMANDS).join("、")}`);
  try { await c[1](); console.log(`${line.trim()}：好了`); } catch (e) { console.log((e as Error).message); } // 腳本只丟 Error
});
