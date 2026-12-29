// 外洩掃描：以每一種身分打開每一頁，看送到瀏覽器的內容。一定要用正式版，開發版的 Flight 會多帶除錯資訊。
import { buildRsc } from "../tools/rsc.ts";
import { serve } from "./serve.ts";

const FORBIDDEN = /CANARY-[\w-]+/g;
type Json = null | boolean | number | string | Json[] | { [k: string]: Json };

/** 列出每個 Client Component 收到哪些欄位，審查時逐一問「它需要這個嗎？」 */
export function clientProps(flight: string): Map<string, Set<string>> {
  const names = new Map<string, string>(), out = new Map<string, Set<string>>();
  const rows = flight.split("\n").flatMap((l) => { const m = l.match(/^(\w+):(I?)([[{].*)$/); return m ? [{ id: m[1]!, isImport: m[2] === "I", value: JSON.parse(m[3]!) as Json }] : []; });
  for (const r of rows) if (r.isImport && Array.isArray(r.value)) names.set(`$L${r.id}`, String(r.value[2]));
  const fields = (v: Json, path: string, into: Set<string>): void => {
    if (Array.isArray(v)) { if (v[0] !== "$") for (const x of v) fields(x, `${path}[]`, into); else into.add(path); }
    else if (v && typeof v === "object") for (const [k, x] of Object.entries(v)) fields(x, path ? `${path}.${k}` : k, into);
    else into.add(path);
  };
  const walk = (v: Json): void => {
    if (Array.isArray(v)) {
      const name = v[0] === "$" && typeof v[1] === "string" ? names.get(v[1]) : undefined;
      if (name) { const set = out.get(name) ?? new Set(); fields(v[3] ?? null, "", set); out.set(name, set); }
      for (const x of v) walk(x);
    } else if (v && typeof v === "object") Object.values(v).forEach(walk);
  };
  rows.forEach((r) => { if (!r.isImport) walk(r.value); });
  return out;
}

async function scan(name: string, overlays: string[]): Promise<number> {
  const app = await buildRsc("ch33/site", overlays), site = await serve(app);
  const found = new Set<string>(), props = new Map<string, Set<string>>();
  for (const who of ["", "yijun", "azhe"]) for (const path of ["/", "/_.rsc"]) {
    const r = await fetch(site.url + path, { headers: { cookie: `session=s-${who}` } });
    const body = await r.text();
    if (!r.ok || body.length < 200) throw new Error(`${path} 沒有正常回應，掃描無效`);
    for (const m of body.match(FORBIDDEN) ?? []) found.add(m);
    if (path.endsWith(".rsc")) for (const [k, v] of clientProps(body)) props.set(k, new Set([...(props.get(k) ?? []), ...v]));
  }
  for (const code of app.client.values()) for (const m of code.match(FORBIDDEN) ?? []) found.add(m);
  await site.close();
  app.cleanup();
  if (!props.size) throw new Error("沒有解析到任何 Client Component，掃描無效");
  console.log(`[${name}] 3 種身分 × 2 種格式，外洩 ${found.size} 項${found.size ? `：${[...found].join("、")}` : ""}`);
  for (const [k, v] of props) console.log(`  ${k} 收到 ${[...v].join("、")}`);
  return found.size;
}
const before = await scan("整個 user 傳下去", []), after = await scan("只傳名字", ["ch33/fixed"]);
if (!before || after) { console.log("掃描器沒有抓到已知的外洩，或修正版仍有外洩"); process.exitCode = 1; }
