// 替聯集加一種狀態，看 tsc 指出幾個地方要改，又漏掉哪些。
import fs from "node:fs";
import path from "node:path";
import { tsc } from "../ch06/lens.ts";

const source = fs.readFileSync(path.join(import.meta.dirname, "state.ts"), "utf8");
const added = source.replace('| { status: "failed"; code: string };', '| { status: "failed"; code: string }\n  | { status: "offline"; bookings: Booking[]; since: string };');
if (added === source) throw new Error("沒有改到檔案，替換的字串對不上");

const dir = fs.mkdtempSync(path.join(import.meta.dirname, "my-"));
try {
  fs.writeFileSync(path.join(dir, "state.ts"), added.replace("../shared", "../../shared"));
  fs.writeFileSync(path.join(dir, "tsconfig.json"), JSON.stringify({ extends: "../../tsconfig.base.json", include: ["."] }));
  const { errors } = tsc(path.relative(path.resolve(import.meta.dirname, ".."), dir));
  const lines = added.split("\n");
  // 錯誤往上找最近的 export，就是要改的地方
  const owner = (n: number): string => lines.slice(0, n).findLast((l) => l.startsWith("export"))?.match(/(?:function|const) (\w+)/)?.[1] ?? "?";
  const fresh = errors.filter((e) => !lines[e.line - 1]!.includes("// 錯"));
  console.log("加上 offline 之後，tsc 新增的錯誤：");
  for (const e of fresh) console.log(`${owner(e.line).padEnd(11)}${e.text.split("\n")[0]!.replace(/^.*?: error /, "")}`);
  const told = new Set(fresh.map((e) => owner(e.line)));
  const silent = ["draw", "bookingsOf", "ANNOUNCE", "canBook"].filter((n) => !told.has(n));
  console.log(`沒有任何提醒：${silent.join("、")}`);
  if (told.size === 0) throw new Error("一個錯誤都沒有，實驗沒有生效");
} finally { fs.rmSync(dir, { recursive: true, force: true }); }
