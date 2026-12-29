// 不打開畫面，直接對自己的示範網站送出 Server Function 的請求。三個版本各試一次。
import { buildRsc } from "../tools/rsc.ts";
import { fileId } from "./ids.ts";
import { serve } from "./serve.ts";

declare global { var __reset: () => void; }
const VERSIONS = { "沒有檢查": [], "只查登入": ["ch33/login"], "三道門": ["ch33/fixed"] } as const;
const quiet = async <T,>(fn: () => Promise<T>) => { const e = console.error; console.error = () => {}; try { return await fn(); } finally { console.error = e; } };

const table: Record<string, string[]> = {};
const add = (row: string, cell: string) => (table[row] ??= [row]).push(cell);
for (const overlays of Object.values(VERSIONS)) {
  const app = await buildRsc("ch33/site", [...overlays]);
  const id = fileId(app);
  const site = await serve(app);
  const cookie = (who: string | null): Record<string, string> => (who ? { cookie: `session=s-${who}` } : {});
  const send = async (who: string | null, action: string, body: FormData | string) => {
    const form = typeof body !== "string"; // 表單：沒有 JavaScript 時的送法；字串：瀏覽器端程式呼叫時的送法
    if (form) body.set(`$ACTION_ID_${id}#${action}`, "");
    const headers = { ...cookie(who), ...(form ? {} : { "x-rsc-action": `${id}#${action}` }) };
    const r = await fetch(site.url + (form ? "/" : "/_.rsc"), { method: "POST", body, headers });
    await r.text().catch(() => "");
    return r.status;
  };
  const page = async () => { const r = await fetch(`${site.url}/`, { headers: cookie("yijun") }); return { status: r.status, html: await r.text().catch(() => "") }; };
  const fresh = (fn: () => Promise<string>) => { globalThis.__reset(); return quiet(fn); };
  const form = (o: Record<string, string>) => { const f = new FormData(); for (const [k, v] of Object.entries(o)) f.set(k, v); return f; };
  const left = (html: string) => (html.includes("供應商來訪") ? "預約還在" : "預約不見了");

  for (const [name, who] of [["沒登入，取消怡君的 6 號", null], ["阿哲登入，取消怡君的 6 號", "azhe"], ["怡君取消自己的 6 號", "yijun"]] as const)
    add(name, await fresh(async () => { const s = await send(who, "cancelBooking", form({ id: "6" })); return `${s}，${left((await page()).html)}`; }));
  add("沒登入，呼叫沒人用的 clearRoom", await fresh(async () => { const s = await send(null, "clearRoom", form({ room: "taipei" })); return `${s}，${left((await page()).html)}`; }));
  add("怡君把主旨改成一個物件", await fresh(async () => { const s = await send("yijun", "renameBooking", '[6,{"a":1}]'); const p = await page(); return `${s}，之後打開頁面 ${p.status}${p.html.includes("供應商來訪") ? "" : "、清單壞了"}`; }));
  await site.close();
  app.cleanup();
}
console.log(["", ...Object.keys(VERSIONS)].join("｜"));
for (const r of Object.values(table)) console.log(r.join("｜"));
const text = Object.values(table).flat().join();
if (!text.includes("403，預約還在") || !text.includes("清單壞了")) throw new Error("結果和正文寫的不同");
