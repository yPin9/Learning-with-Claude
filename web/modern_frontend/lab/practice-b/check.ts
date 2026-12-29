// 檢查你的用戶端。用法：node practice-b/check.ts practice-b/my-client（目錄裡要有 client.ts）
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { tsc } from "../ch06/lens.ts";
import { start } from "../server/api.ts";
import { check, finish } from "../tools/check.ts";

const HERE = import.meta.dirname, LAB = path.resolve(HERE, "..");
const dir = path.resolve(process.argv[2] ?? "practice-b/my-client"), file = path.join(dir, "client.ts");
if (!fs.existsSync(file)) {
  console.error(`找不到 ${path.relative(LAB, file)}。先執行：cp -R practice-b/starter practice-b/my-client`);
  process.exit(2);
}

// ── 型別：把 calls.ts 接到你的檔案，逐行核對誰該紅 ──────────────
console.log("型別");
const lines = fs.readFileSync(path.join(HERE, "calls.ts"), "utf8").split("\n");
const work = fs.mkdtempSync(path.join(HERE, "my-check-"));
process.once("exit", () => fs.rmSync(work, { recursive: true, force: true }));
const toWork = (p: string): string => path.relative(work, p).split(path.sep).join("/");
const source = lines.join("\n").replace('"CLIENT"', JSON.stringify(toWork(file))).replaceAll('"../ch08', '"../../ch08').replaceAll('"../shared', '"../../shared');
fs.writeFileSync(path.join(work, "calls.ts"), source);
fs.writeFileSync(path.join(work, "tsconfig.json"), JSON.stringify({ extends: "../../tsconfig.base.json", files: ["calls.ts"] }));
const { errors } = tsc(work);
const inFile = (f: string) => errors.filter((e) => path.resolve(LAB, e.file) === f); // ch09/path.ts 本來就有示範用的錯誤，不算
const own = inFile(file), calls = inFile(path.join(work, "calls.ts"));
check("client.ts 本身沒有型別錯誤", own.length === 0, own[0]?.text.split("\n")[0]);
let red = 0;
lines.forEach((l, i) => {
  const why = /\/\/ 要紅：(.+)$/.exec(l)?.[1];
  if (!why) return;
  red++;
  const hit = calls.find((e) => e.line === i + 1);
  check(`該紅的有紅：${why}`, !!hit, hit?.code ?? "沒有報錯");
});
if (red !== 6) throw new Error(`calls.ts 應該有 6 行要紅，讀到 ${red} 行`);
const surprise = calls.filter((e) => !lines[e.line - 1]?.includes("// 要紅："));
check("正確的呼叫與推論結果沒有報錯", surprise.length === 0, surprise[0] ? `第 ${surprise[0].line} 行 ${surprise[0].code}` : "");
const loose = fs.readFileSync(file, "utf8").split("\n").findIndex((l) => /(:|<|as)\s*any\b|@ts-(ignore|expect-error|nocheck)/.test(l.replace(/\/\/ .*/, (c) => (c.includes("@ts-") ? c : ""))));
check("沒有用 any 或 @ts- 註解消音", loose < 0, loose < 0 ? "" : `第 ${loose + 1} 行`);

// ── 行為：對著假後端與幾種壞掉的回應實際呼叫 ───────────────────
console.log("行為");
type Reply = { ok?: boolean; data?: unknown; error?: { code?: string } & Record<string, unknown> };
type Call = (key: string, options?: unknown) => Promise<Reply>;
const { createClient } = await import(pathToFileURL(file).href) as { createClient: (o: { baseUrl?: string; fetch?: typeof fetch }) => Call };
const server = await start(), dirty = await start({ seed: "dirty" });
const sent: { url: string; init: RequestInit | undefined }[] = [];
const spy: typeof fetch = (url, init) => { sent.push({ url: String(url), init }); return fetch(url, init); };
const api = createClient({ baseUrl: server.url, fetch: spy });
const faked = (reply: () => Promise<Response>) => createClient({ baseUrl: "http://fake", fetch: reply });
async function test(name: string, run: () => Promise<[boolean, unknown]>): Promise<void> {
  try { const [ok, got] = await run(); check(name, ok, ok ? "" : `得到 ${JSON.stringify(got)?.slice(0, 120)}`); }
  catch (e) { check(name, false, `丟出例外：${(e as Error).message}`); }
}
const code = (r: Reply): string | undefined => (r.ok === false ? r.error?.code : undefined);
const draft = { room: "seoul", title: "面談", date: "2026-12-03", start: "09:00", end: "10:00" };
const at = { params: { id: 1 } };
try {
  await test("讀會議室", async () => { const r = await api("GET /api/rooms"); return [r.ok === true && Array.isArray(r.data) && r.data.length === 3, r]; });
  await test("查詢參數有送出去", async () => { const r = await api("GET /api/bookings", { query: { date: "2026-12-03" } }); return [r.ok === true && Array.isArray(r.data) && r.data.length === 2, r]; });
  await test("新增、修改、刪除同一筆", async () => {
    const made = await api("POST /api/bookings", { body: draft }), id = (made.data as { id: number } | undefined)?.id;
    const moved = await api("PATCH /api/bookings/:id", { params: { id }, body: { start: "09:30" } });
    const gone = await api("DELETE /api/bookings/:id", { params: { id } });
    return [made.ok === true && (moved.data as { version?: number } | undefined)?.version === 2 && gone.ok === true, [made, moved, gone]];
  });
  await test("時段衝突：E-4090，帶著撞到的時段", async () => { const r = await api("POST /api/bookings", { body: { ...draft, room: "taipei", start: "10:30", end: "11:30" } }); return [code(r) === "E-4090" && (r.error?.conflict as { start?: string } | undefined)?.start === "10:00", r]; });
  await test("欄位錯誤：E-4012，指出欄位", async () => { const r = await api("POST /api/bookings", { body: { ...draft, end: "08:30" } }); return [code(r) === "E-4012" && r.error?.field === "end", r]; });
  await test("別人的預約：E-4030", async () => { const r = await api("DELETE /api/bookings/:id", { params: { id: 4 } }); return [code(r) === "E-4030", r]; });
  await test("版本過期：E-4120，帶著目前的內容", async () => { const r = await api("PATCH /api/bookings/:id", { ...at, body: { title: "晨會" }, headers: { "if-match": "0" } }); return [code(r) === "E-4120" && (r.error?.current as { version?: number } | undefined)?.version === 1, r]; });
  await test("參數有編碼：1/2 不會變成兩段路徑", async () => { const r = await api("DELETE /api/bookings/:id", { params: { id: "1/2" } }); return [code(r) === "E-4040" && (sent.at(-1)?.url.endsWith("/api/bookings/1%2F2") ?? false), sent.at(-1)?.url]; });
  await test("表上沒列的欄位不會送出去", async () => { await api("PATCH /api/bookings/:id", { ...at, body: { title: "週會", note: "內部備註" } }); const body = String(sent.at(-1)?.init?.body); return [body.includes("週會") && !body.includes("note"), body]; });
  await test("壞資料：BAD_RESPONSE，不會當成成功", async () => { const r = await createClient({ baseUrl: dirty.url })("GET /api/bookings", { query: { date: "2026-12-03" } }); return [code(r) === "BAD_RESPONSE", r]; });
  await test("502 回 HTML：BAD_RESPONSE，保留狀態碼", async () => { const r = await faked(async () => new Response("<html>", { status: 502 }))("GET /api/rooms"); return [code(r) === "BAD_RESPONSE" && r.error?.status === 502, r]; });
  await test("不認得的錯誤碼：BAD_RESPONSE", async () => { const r = await faked(async () => Response.json({ code: "E-9999" }, { status: 400 }))("GET /api/rooms"); return [code(r) === "BAD_RESPONSE", r]; });
  await test("斷線：NETWORK", async () => { const r = await faked(async () => { throw new TypeError("fetch failed"); })("GET /api/rooms"); return [code(r) === "NETWORK", r]; });
  const before = sent.length;
  const refused = await api("DELETE /api/bookings/:id", {}).then(() => false, () => true);
  check("繞過型別、少給參數：丟例外，而且沒有送出請求", before > 0 && refused && sent.length === before, before === 0 ? "正常的呼叫也沒有送出過請求" : refused ? "" : "沒有丟例外");
} finally { await Promise.all([server.close(), dirty.close()]); }
finish();
