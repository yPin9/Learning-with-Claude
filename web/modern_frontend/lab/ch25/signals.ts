// 一個 fetch 有很多種不成功。哪些要告訴使用者，哪些該安靜，先看它們長什麼樣子。
import { start } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const built = await buildApp({ root: "ch25" });
let closed = 0, finished = 0;
const got: Record<string, string> = {};
try {
  await stage({
    built,
    server: {
      handler: async (req, res) => {
        if (req.url === "/half") { res.writeHead(200, { "content-type": "application/json" }); res.write('[{"id":'); return true; } // 標頭先到，內容永遠不完
        if (req.url === "/html") { res.writeHead(502, { "content-type": "text/html" }).end("<h1>Bad Gateway</h1>"); return true; }
        if (req.url === "/slow") {
          res.on("close", () => { if (!res.writableFinished) closed++; });
          await new Promise((r) => setTimeout(r, 300));
          finished++; // 查詢做完了，不管還有沒有人在等
          res.writeHead(200).end("[]");
          return true;
        }
        return false;
      },
    },
  }, async ({ page }) => {
    const ask = (name: string, fn: () => Promise<string>) => page.evaluate(fn).then((v) => { got[name] = v; console.log(`${name}｜${v}`); });
    await page.evaluate(() => {
      const w = globalThis as unknown as { tell: (p: Promise<unknown>, s?: AbortSignal) => Promise<string> }; // 量測用的小工具，只放在這一頁
      w.tell = (p, s) => p.then(() => "成功", (e: unknown) => `${e instanceof Error ? `${e.name}` : `不是 Error，是${typeof e === "string" ? "字串" : typeof e}「${String(e)}」`}｜${s ? s.aborted : "—"}`);
    });
    console.log("情況｜拿到的錯誤｜signal.aborted");
    type W = { tell: (p: Promise<unknown>, s?: AbortSignal) => Promise<string> };
    await ask("換日期，自己取消", () => { const c = new AbortController(), p = fetch("/slow", { signal: c.signal }); setTimeout(() => c.abort(), 50); return (globalThis as unknown as W).tell(p, c.signal); });
    await ask("取消時附了理由", () => { const c = new AbortController(), p = fetch("/slow", { signal: c.signal }); setTimeout(() => c.abort("換日期了"), 50); return (globalThis as unknown as W).tell(p, c.signal); });
    await ask("標頭到了，內容讀到一半才取消", () => { const c = new AbortController(), p = fetch("/half", { signal: c.signal }).then((r) => r.json()); setTimeout(() => c.abort(), 100); return (globalThis as unknown as W).tell(p, c.signal); });
    await ask("太久，逾時", () => { const s = AbortSignal.timeout(80); return (globalThis as unknown as W).tell(fetch("/slow", { signal: s }), s); });
    await ask("any：先逾時", () => { const c = new AbortController(), s = AbortSignal.any([c.signal, AbortSignal.timeout(80)]); return (globalThis as unknown as W).tell(fetch("/slow", { signal: s }), c.signal); });
    await ask("閘道回了 HTML", () => (globalThis as unknown as W).tell(fetch("/html").then((r) => r.json())));
    await page.context().setOffline(true);
    await ask("斷線", () => (globalThis as unknown as W).tell(fetch("/slow")));
    await page.context().setOffline(false);
    await page.waitForTimeout(400);

    console.log("-- 取消只管 fetch，不管你後面的程式");
    const after = await page.evaluate(async () => {
      const c = new AbortController(), done: string[] = [];
      const work = (async () => {
        await (await fetch("/api/rooms", { signal: c.signal })).json();
        await new Promise((r) => setTimeout(r, 50)); // 回來之後還有別的等待：再抓一份、檢查格式、讀 IndexedDB
        done.push("更新畫面");
      })();
      setTimeout(() => c.abort(), 30);
      await work;
      return `取消了：${c.signal.aborted}，還是執行了：${done.join() || "沒有"}`;
    });
    console.log(after);
    check("取消之後，後面的程式照樣執行", after.includes("true") && after.includes("更新畫面"));
  });
} finally { built.cleanup(); }
console.log(`-- 後端的 /slow：${closed} 次對方先掛斷，仍然做完 ${finished} 次查詢`);
check("取消沒有讓後端停下來", closed >= 4 && finished === closed, `${closed}、${finished}`);
check("自訂理由會讓判斷名稱的程式失效", got["取消時附了理由"]!.startsWith("不是 Error"));
check("逾時和取消名稱不同", got["換日期，自己取消"]!.startsWith("AbortError") && got["太久，逾時"]!.startsWith("TimeoutError"));
check("any 逾時時，自己的 signal 仍是 false", got["any：先逾時"] === "TimeoutError｜false");

console.log("-- 後端也聽掛斷：每 50 毫秒檢查一次還有沒有人在等");
{
  let steps = 0;
  const server = await start({
    handler: async (req, res) => {
      if (req.url !== "/scan") return false;
      const stop = new AbortController();
      res.on("close", () => stop.abort());
      for (let i = 0; i < 10 && !stop.signal.aborted; i++) { await new Promise((r) => setTimeout(r, 50)); steps++; }
      res.end("[]");
      return true;
    },
  });
  await fetch(`${server.url}/scan`, { signal: AbortSignal.timeout(120) }).catch(() => {});
  await new Promise((r) => setTimeout(r, 600));
  await server.close();
  console.log(`10 段工作，${steps < 10 ? "做到一半就停" : "全部做完"}`);
  check("後端聽了掛斷就能提早停", steps > 0 && steps < 10);
}
finish();
