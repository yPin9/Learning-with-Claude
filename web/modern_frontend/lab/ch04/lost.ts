// 忘記 await，錯誤跑去哪裡？同一段程式在 Node 與瀏覽器各跑一次。
import { spawnSync } from "node:child_process";
import { serve } from "../ch02/serve.ts";

const code = (word: string) => `
  async function save() { throw new Error("儲存失敗"); }
  async function submit() {
    try { ${word} save(); console.log("畫面顯示：已儲存"); }
    catch (e) { console.log("畫面顯示：" + e.message); }
  }
  submit();
  setTimeout(() => console.log("之後，程式還活著"), 50);`;

for (const [word, name] of [["await", "有 await"], ["", "忘記 await"]] as const) {
  const r = spawnSync(process.execPath, ["-e", code(word)], { encoding: "utf8" });
  console.log(`Node，${name}：${r.stdout.trim().split("\n").join(" → ")}（結束碼 ${r.status}）`);
}
await serve({
  "await.html": `<!doctype html><meta charset="utf-8"><title>t</title><script>${code("await")}</script>`,
  "lost.html": `<!doctype html><meta charset="utf-8"><title>t</title><script>
    addEventListener("unhandledrejection", (e) => console.log("unhandledrejection 事件：" + e.reason.message));${code("")}</script>`,
}, async (browser, url) => {
  for (const [file, name] of [["await.html", "有 await"], ["lost.html", "忘記 await"]] as const) {
    const p = await browser.newPage(), lines: string[] = [];
    p.on("console", (m) => lines.push(m.text()));
    await p.goto(`${url}/${file}`);
    await p.waitForTimeout(150);
    if (!lines.length) throw new Error("沒有任何輸出，量測無效");
    console.log(`瀏覽器，${name}：${lines.join(" → ")}`);
    await p.close();
  }
});
