// Server Component 傳給 Client Component 的 props，哪些過得去？用開發版，錯誤訊息才完整。
import { buildRsc } from "../tools/rsc.ts";

const app = await buildRsc("ch32/props", [], "development");
const errors: string[] = [], log = console.error;
console.error = (...a: unknown[]) => { errors.push(a.map((x) => (x instanceof Error ? x.message : String(x))).join(" ")); };
const get = async (name: string) => (await app.fetch(new Request(`http://x/?case=${encodeURIComponent(name)}`))).text();
const names = [...(await get("")).matchAll(/<li>(.*?)<\/li>/g)].map((m) => m[1]!);
if (names.length < 10) throw new Error("沒有讀到案例清單");
const failed: string[] = [];
for (const name of names) {
  errors.length = 0;
  const html = await get(name);
  const got = html.match(/<p id="got">(.*?)<\/p>/)?.[1]?.replace(/<!-- -->/g, "").replace(/<[^>]+>/g, "").replaceAll("&gt;", ">");
  if (got) { console.log(`可以｜${name}｜${got.slice(0, 60)}`); continue; }
  failed.push(name);
  const why = errors.find((e) => /Client Component|passed/.test(e))?.replace(/^\[server\] /, "").split("\n")[0] ?? errors[0] ?? "沒有訊息";
  console.log(`不行｜${name}｜${why.split(/(?<=\.) /)[0]}`);
}
console.error = log;
app.cleanup();
if (failed.length !== 3) throw new Error(`預期 3 種不行，實際 ${failed.join("、")}`);
