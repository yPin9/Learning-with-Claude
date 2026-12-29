// 真的排程板：斷線期間的變動、伺服器暫時回 503、多分頁、密集通知、自己的寫入。
import type { Page } from "@playwright/test";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage, type Stage } from "../tools/stage.ts";
import { VERSIONS } from "./versions.ts";

const until = async (what: string, ok: () => boolean | Promise<boolean>, ms = 4000) => {
  for (const end = performance.now() + ms; performance.now() < end; await new Promise((r) => setTimeout(r, 30))) if (await ok()) return true;
  if (what) throw new Error(`等不到：${what}`);
  return false;
};
const has = (p: Page, id: number) => p.locator(`.block[data-id="${id}"]`).count().then((n) => n > 0);
const gets = (s: Stage) => s.server.calls.filter((c) => c.method === "GET" && c.path.startsWith("/api/bookings")).length;
/** 志明在別的電腦上訂了一筆，回傳編號。 */
async function book(s: Stage, start: string, room = "seoul"): Promise<number> {
  const end = start.replace(":00", ":30");
  const res = await s.page.request.post(`${s.url}/api/bookings`, { headers: { "x-user": "zhiming" }, data: { room, title: "志明的會", date: "2026-12-02", start, end } });
  if (!res.ok()) throw new Error(`訂不到：${await res.text()}`);
  return ((await res.json()) as { id: number }).id; // 上一行確認過是 201
}
const got: Record<string, Record<string, number | boolean>> = {};
for (const [name, overlays] of VERSIONS) {
  const g: Record<string, number | boolean> = (got[name] = {});
  const built = await buildApp({ overlays: [...overlays] });
  let down = false;
  const server = { handler: (req: { url?: string }, res: { writeHead: (n: number) => { end: () => void } }) => {
    if (!down || req.url !== "/api/events") return false;
    res.writeHead(503).end(); return true;
  } };
  try {
    console.log(`== ${name}`);
    await stage({ built, server }, async (s) => {
      await until("連上", () => s.server.live() === 1);
      await until("第一份資料", () => has(s.page, 5));
      await s.page.waitForTimeout(700); // 等開頭的合併間隔過去
      // 一、斷線，期間有人訂了一筆
      s.server.dropLive();
      const lost = await book(s, "17:00");
      await until("重新連上", () => s.server.live() === 1);
      g.lost = await until("", () => has(s.page, lost), 1500);
      console.log(`斷線期間別人訂了一筆，重新連上之後：${g.lost ? "看得到" : "看不到"}`);
      // 二、下一次有變動時才一起出現
      const later = await book(s, "18:00");
      await until("下一次變動", () => has(s.page, later));
      // 三、密集通知
      await s.page.waitForTimeout(700);
      let from = gets(s);
      for (let i = 0; i < 50; i++) {
        s.server.push({ type: "updated", booking: { id: 5, room: "tokyo", title: "專案週報", date: "2026-12-02", start: "15:00", end: "16:00", owner: "zhiming", bookedFor: null, version: i + 2 } });
        await s.page.waitForTimeout(20);
      }
      await s.page.waitForTimeout(800);
      g.burst = gets(s) - from;
      // 四、自己訂一筆
      from = gets(s);
      await s.page.locator('[data-room="taipei"] [data-start="19:00"]').click();
      await s.page.locator("#title").fill("面談");
      await s.page.locator("#submit").click();
      await until("自己的預約", async () => (await s.page.locator(".block.mine").count()) === 2);
      await s.page.waitForTimeout(800);
      g.own = gets(s) - from;
      console.log(`一秒內 50 次變動：重抓 ${g.burst} 次；自己訂一筆：重抓 ${g.own} 次`);
      // 五、重新部署，通知的端點暫時回 503
      down = true;
      s.server.dropLive();
      await s.page.waitForTimeout(1200);
      down = false;
      g.back = await until("", () => s.server.live() === 1, 5000);
      console.log(`通知端點回了一秒的 503：恢復正常後 5 秒內，${g.back ? "連回來了" : "沒有再連"}`);
    });
    await stage({ built }, async (s) => {
      const pages = [s.page];
      for (let i = 1; i < 4; i++) { const p = await s.page.context().newPage(); await p.goto(s.url); pages.push(p); }
      for (const p of pages) await until("四個分頁都有資料", () => has(p, 5));
      await s.page.waitForTimeout(700);
      g.tabs = s.server.live();
      const seen = async (id: number, who: Page[]) => (await Promise.all(who.map((p) => until("", () => has(p, id), 1500)))).filter(Boolean).length;
      const one = await seen(await book(s, "17:00"), pages);
      console.log(`四個分頁：連線 ${g.tabs} 條，別人訂了一筆，${one} 個分頁看得到`);
      if (name === "ch17/app") return;
      await pages[0]!.close(); // 正在負責連線的那一個
      s.page = pages[1]!;
      await until("有人接手", () => s.server.live() === 1);
      g.takeover = await seen(await book(s, "18:00"), pages.slice(1));
      console.log(`關掉負責連線的分頁：剩下的 ${g.takeover} 個都看得到新的變動`);
      // 無頭瀏覽器裡的分頁永遠算「看得見」，也凍結不了，所以自己改 document.hidden、自己發事件。這是模擬。
      const hide = (p: Page, hidden: boolean) => p.evaluate((v) => {
        Object.defineProperty(document, "hidden", { value: v, configurable: true });
        document.dispatchEvent(new Event("visibilitychange"));
      }, hidden);
      await s.page.waitForTimeout(700);
      for (const p of pages.slice(2)) await hide(p, true);
      const from = gets(s), third = await book(s, "19:00");
      await until("看得見的分頁", () => has(pages[1]!, third));
      await s.page.waitForTimeout(700);
      g.quiet = gets(s) - from;
      for (const p of pages.slice(2)) await hide(p, false);
      const caught = await seen(third, pages.slice(2));
      console.log(`三個分頁只有一個在看：一次變動重抓 ${g.quiet} 次；另外 ${caught} 個切回來時補上`);
      g.caught = caught;
      const events = () => s.server.calls.filter((c) => c.path === "/api/events").length, opened = events();
      await Promise.all(pages.slice(1).map((p) => p.evaluate(async () => {
        const mine = (await navigator.locks.query()).held?.[0]?.clientId, me = await new Promise<string | undefined>((r) => {
          void navigator.locks.request(`who-${Math.random()}`, async (l) => { r((await navigator.locks.query()).held?.find((h) => h.name === l?.name)?.clientId); });
        });
        if (mine === me) document.dispatchEvent(new Event("freeze"));
      })));
      await until("凍結後換人", () => events() > opened && s.server.live() === 1);
      console.log(`負責的分頁收到凍結事件：連線換手，仍是 ${s.server.live()} 條`);
      g.frozen = s.server.live();
    });
  } finally { built.cleanup(); }
}
const [a, b] = [got["ch17/app"]!, got["ch30/app"]!];
check("只靠自動重連會漏掉，重連後重抓不會", !a.lost && b.lost === true);
check("50 次變動合併成幾次重抓", a.burst === 50 && Number(b.burst) <= 8, `${a.burst} → ${b.burst}`);
check("503 之後，內建重連放棄，自己寫的會回來", !a.back && b.back === true);
check("四個分頁的連線", a.tabs === 4 && b.tabs === 1, `${a.tabs} → ${b.tabs}`);
check("交班後照常更新", b.takeover === 3 && b.frozen === 1);
check("看不見的分頁先不重抓，切回來再補", b.quiet === 1 && b.caught === 2, `${b.quiet} 次`);
finish();
