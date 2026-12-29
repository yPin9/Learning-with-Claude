// 檢查器自己可靠嗎？把解答弄壞七種，再加一種「搶回焦點」的補救，每一種都要變紅。
import fs from "node:fs";
import path from "node:path";
import type { Browser } from "@playwright/test";
import { withBrowser } from "../tools/stage.ts";
import { checkBoard } from "./check.ts";

const HERE = import.meta.dirname;
type Edit = [file: "main.ts" | "render.ts", from: string, to: string];
const BREAKS: [name: string, from: "solution" | "naive", edits: Edit[]][] = [
  ["不取消舊請求", "solution", [["main.ts", "pending.abort();\n  const { signal } = (pending = new AbortController());", "const { signal } = new AbortController();"]]],
  ["讀取中留著舊預約", "solution", [["main.ts", "bookings: [], status", "status"]]],
  ["每一格各掛一個監聽器", "solution", [["main.ts", "if (rebuilt) board.innerHTML = next.board;", 'if (rebuilt) { board.innerHTML = next.board; for (const b of board.querySelectorAll("button")) b.addEventListener("click", () => {}); }']]],
  ["沒有跳脫主旨", "solution", [["render.ts", "${esc(b.title)}", "${b.title}"]]],
  ["render 自己去讀輸入框", "solution", [["render.ts", "s.query.trim()", '(document.querySelector("#query") as HTMLInputElement).value.trim()']]],
  ["不看 res.ok", "solution", [["main.ts", "if (!res.ok) throw", "if (false) throw"]]],
  ["用當地時區顯示日期", "solution", [["render.ts", ', timeZone: "UTC" }', " }"]]],
  ["整頁重畫，再把焦點搶回來", "naive", [["main.ts", "app.innerHTML = render(state);", 'const id = document.activeElement?.id;\n  app.innerHTML = render(state);\n  if (id) document.getElementById(id)?.focus();']]],
];

async function red(browser: Browser, base: string, edits: Edit[]): Promise<string[]> {
  const dir = fs.mkdtempSync(path.join(HERE, "my-broken-"));
  try {
    fs.cpSync(path.join(HERE, base), dir, { recursive: true });
    for (const [name, from, to] of edits) {
      const file = path.join(dir, name), code = fs.readFileSync(file, "utf8");
      if (!code.includes(from)) throw new Error(`解答改過了，${name} 找不到：${from}`);
      fs.writeFileSync(file, code.replace(from, () => to));
    }
    return (await checkBoard(dir, browser)).filter((i) => !i.ok).map((i) => `${i.name}：${i.detail}`);
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
}

await withBrowser(async (browser) => {
  let missed = 0;
  // 三個一組同時跑：共用一個瀏覽器，各自有自己的後端與瀏覽環境。
  const lists: string[][] = [];
  for (let i = 0; i < BREAKS.length; i += 3) lists.push(...(await Promise.all(BREAKS.slice(i, i + 3).map(([, base, edits]) => red(browser, base, edits)))));
  for (const [i, [name]] of BREAKS.entries()) {
    const list = lists[i]!;
    if (!list.length) missed++;
    console.log(`${name}：${list.length} 項變紅`);
    for (const l of list) console.log(`  ${l.slice(0, 120)}`);
  }
  console.log(missed ? `有 ${missed} 種壞法沒被抓到` : `${BREAKS.length} 種壞法都抓得到`);
  process.exitCode = missed ? 1 : 0;
});
