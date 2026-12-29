// Server Function 需要的額外資料會先送到瀏覽器、再送回來。看得到嗎？改得動嗎？
import { buildRsc } from "../tools/rsc.ts";

declare global { var __got: string; }
const app = await buildRsc("ch33/closure");
const html = await (await app.fetch(new Request("http://x/"))).text();
const formOf = (id: string) => html.match(new RegExp(`<form id="${id}".*?</form>`, "s"))![0];
const fieldsOf = (id: string) => [...formOf(id).matchAll(/name="([^"]+)"(?: value="([^"]*)")?/g)].map((m) => [m[1]!, (m[2] ?? "").replaceAll("&quot;", '"')] as const);
const post = async (fields: (readonly [string, string])[]) => {
  globalThis.__got = "沒有執行";
  const body = new FormData();
  for (const [k, v] of fields) body.set(k, v);
  const e = console.error; console.error = () => {};
  try { await (await app.fetch(new Request("http://x/", { method: "POST", body }))).text(); } catch { /* 解不開就丟例外 */ } finally { console.error = e; }
  return globalThis.__got;
};
const seen: string[] = [];
for (const [id, name, secret] of [["closure", "閉包捕捉", "CANARY-CLOSURE"], ["bind", "用 bind 綁定", "CANARY-BIND"]] as const) {
  const fields = fieldsOf(id);
  const plain = fields.findIndex(([, v]) => v.includes(secret)); // 找不到原文時，最長的欄位就是加密後的資料
  const at = plain >= 0 ? plain : fields.reduce((best, [, v], i) => (v.length > fields[best]![1].length ? i : best), 0);
  const payload = fields[at]![1];
  console.log(`${name}｜HTML 裡${formOf(id).includes(secret) ? "看得到" : "看不到"}原文｜${payload.length > 60 ? `一串 ${payload.length} 字的密文` : payload}`);
  seen.push(await post(fields));
  console.log(`  原樣送回 → ${seen.at(-1)}`);
  const edit = id === "bind" ? payload.replace("6", "1") : payload.slice(0, -4) + (payload.at(-4) === "A" ? "B" : "A") + payload.slice(-3);
  const changed = fields.map(([k, v], i) => [k, i === at ? edit : v] as const);
  if (String(changed) === String(fields)) throw new Error("沒有改到任何東西，實驗無效");
  seen.push(await post(changed));
  console.log(`  改過再送 → ${seen.at(-1)}`);
}
app.cleanup();
if (seen[1] !== "沒有執行" || seen[3] !== "bind：1") throw new Error("結果和正文寫的不同");
