// 逐步放大、新舊互通、一秒退回。
import { check, finish } from "../tools/check.ts";
import { withBrowser } from "../tools/stage.ts";
import { assemble } from "./assemble.ts";
import { run } from "./checks.ts";
import { front, type Flags } from "./front.ts";
import { start } from "./legacy/server.mjs";

const old = await assemble(null), next = await assemble("2"), legacy = await start({ publicDir: old.dir, latency: 0 });
const flags: Flags = { newBookingForm: 0 }, door = await front({ legacy: legacy.url, next: next.dir, flags });
const users = Array.from({ length: 200 }, (_, i) => `u${i}`);
const isNew = async (user: string) => (await (await fetch(`${door.url}/book.html`, { headers: { cookie: `user=${user}` } })).text()).includes("form-island");
const seeing = async () => { const all = await Promise.all(users.map(isNew)); return new Set(users.filter((_, i) => all[i])); };
try {
  let before = new Set<string>();
  for (const p of [0, 10, 50]) {
    flags.newBookingForm = p;
    const now = await seeing();
    check(`旗標 ${p}%`, [...before].every((u) => now.has(u)), `200 人裡 ${now.size} 人看到新版，之前看到的都還在`);
    before = now;
  }
  const a = [...before][0]!, b = users.find((u) => !before.has(u))!;
  await withBrowser(async (browser) => {
    const as = async (user: string) => { const c = await browser.newContext(); await c.addCookies([{ name: "user", value: user, url: door.url }]); return c.newPage(); };
    for (const [name, user] of [["新版", a], ["舊版", b]] as const) {
      const r = [...(await run(await as(user), door.url)).values()];
      check(`經過門口，${name}通過同一套檢查`, r.every(Boolean), `${r.filter(Boolean).length}/${r.length}`);
    }
    const tab = await as(a);
    await tab.goto(`${door.url}/book.html`); await tab.waitForSelector("select");
    flags.newBookingForm = 0; // 發現問題，關掉
    check("關掉之後，下一次開頁就是舊版", (await seeing()).size === 0);
    await tab.selectOption("select", "seoul");
    for (const [k, v] of Object.entries({ title: "面談", date: "2026/12/09", start: "10:00", end: "11:00", attendees: "2", dept: "R1", ext: "1", cost: "C1", purpose: "x" })) await tab.fill(`[name=${k}]`, v);
    await tab.click("#submit");
    check("還開著新版的分頁也能訂完", await tab.waitForFunction(() => document.querySelector("#msg")?.textContent === "作業完成", null, { timeout: 1500 }).then(() => true, () => false));
  });
} finally { await door.close(); await legacy.close(); old.cleanup(); next.cleanup(); }
finish();
