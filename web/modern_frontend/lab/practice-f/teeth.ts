// 檢查器自己可靠嗎？弄壞的版本要在指定的那一項變紅；取向不同但合理的寫法要全綠。
// 加 --leaks 會另外跑「弄壞了卻仍然全綠」的清單，確認正文寫的漏洞是真的。
process.env.TZ = "Pacific/Honolulu"; // 和 check.ts 一樣
import "../ch31/env.ts";
import fs from "node:fs";
import path from "node:path";
import { withBrowser } from "../tools/stage.ts";
import { checkSite, type Item } from "./check.ts";

process.setMaxListeners(200); // 每次打包都會登記「結束時清掉暫存檔」
const HERE = import.meta.dirname;
type Swap = [file: string, from: string, to: string];
type Change = { name: string; base: "hydrate" | "enhance" | "plain"; swaps: Swap[]; red: string };
const PAGE = "src/Page.tsx", MAIN = "src/main.tsx", SITE = "site.ts", PUBLIC = "public.ts";
const CARD = "<section data-room={room.id}", NARROW = 'className={typeof window !== "undefined" && innerWidth < 600 ? "narrow" : undefined}';
const EFFECT = "    if (parsePeople(early) !== people) search(early);\n";
const NOTE = '{r.note && <p className="note">{r.note}</p>}';

const BROKEN: Change[] = [
  { name: "先不渲染，掛載之後才顯示清單", base: "hydrate", swaps: [[PAGE, "  return (\n    <>\n      <form", "  const [mounted, setMounted] = useState(false);\n  useEffect(() => setMounted(true), []);\n  if (!mounted) return <p>讀取中</p>;\n  return (\n    <>\n      <form"]], red: "關掉 JavaScript 也讀得到" },
  { name: "日期沒有指定時區", base: "hydrate", swaps: [[PAGE, "formatDate(data.today)", 'new Date(data.today).toLocaleDateString("zh-TW", { month: "long", day: "numeric" })']], red: "關掉 JavaScript 也讀得到" },
  { name: "屬性不一致：依螢幕寬度給 class", base: "hydrate", swaps: [[PAGE, CARD, `${CARD} ${NARROW}`]], red: "水合零警告" },
  { name: "同上，而且 site.ts 不理會 mode", base: "hydrate", swaps: [[PAGE, CARD, `${CARD} ${NARROW}`], [SITE, '"src/main.tsx"), mode)', '"src/main.tsx"), "production")']], red: "水合零警告" },
  { name: "文字不一致，又把 onRecoverableError 換成空函式", base: "hydrate", swaps: [[PAGE, "<h1>北辰設計的會議室</h1>", '<h1>{typeof window === "undefined" ? "會議室" : "北辰設計的會議室"}</h1>'], [MAIN, "<Document data={data} />)", "<Document data={data} />, { onRecoverableError() {} })"]], red: "程式晚到" },
  { name: "createRoot 直接蓋過伺服器的 HTML", base: "hydrate", swaps: [[MAIN, "import { hydrateRoot }", "import { createRoot }"], [MAIN, "hydrateRoot(document, <Document data={data} />)", "createRoot(document).render(<Document data={data} />)"]], red: "程式晚到" },
  { name: "沒有補上早到的字", base: "hydrate", swaps: [[PAGE, EFFECT, ""]], red: "程式晚到" },
  { name: "屬性裡放亂數", base: "hydrate", swaps: [[PAGE, CARD, `${CARD} data-key={Math.random()} suppressHydrationWarning`]], red: "相同的 HTML" },
  { name: "JSON.stringify 直接放進 <script>", base: "hydrate", swaps: [[PAGE, "safeJson(data)", "JSON.stringify(data)"]], red: "資料裡的 HTML" },
  { name: "只跳脫 </script，沒有管 <!--", base: "hydrate", swaps: [[PAGE, "safeJson(data)", 'JSON.stringify(data).replaceAll("</script", "<\\\\/script")']], red: "資料裡的 HTML" },
  { name: "整筆預約都傳給瀏覽器", base: "hydrate", swaps: [[SITE, "{ ...toPublic(await load()), people", "{ ...toPublic(await load()), ...{ all: (await load()).bookings }, people"]], red: "主旨與人名" },
  { name: "目前的篩選放在模組變數", base: "hydrate", swaps: [[SITE, "const SORRY", "let current: number | null = null;\nconst SORRY"], [SITE, "        const data: PageData", '        current = parsePeople(url.searchParams.get("people"));\n        const data: PageData'], [SITE, 'people: parsePeople(url.searchParams.get("people")), css', "people: current, css"]], red: "同時來的請求" },
  { name: "錯誤頁印出例外", base: "hydrate", swaps: [[SITE, "} catch {", "} catch (e) {"], [SITE, "res.end(SORRY)", "res.end(SORRY + String(e))"]], red: "資料庫壞掉" },
  { name: "沒有接住 load() 的例外", base: "hydrate", swaps: [[SITE, "} catch {", "} catch (e) {\n        throw e;"]], red: "資料庫壞掉" },
  { name: "為了驗證資料，把 zod 帶進瀏覽器", base: "hydrate", swaps: [[MAIN, "// 同一台", 'import { z } from "zod";\nz.object({ today: z.string() }).parse({ today: "" });\n// 同一台']], red: "預算" },
  { name: "用 Number() 轉人數，不管 NaN", base: "hydrate", swaps: [[PUBLIC, "return n > 0 ? n : null", "return n > 0 ? n : text ? Number(text) : null"]], red: "網址決定篩選" },
  { name: "地圖網址原樣輸出", base: "hydrate", swaps: [[PUBLIC, 'URL.parse(r.mapUrl)?.protocol === "https:" ? r.mapUrl : null', "r.mapUrl"]], red: "地圖" },
  { name: "公告用 dangerouslySetInnerHTML", base: "enhance", swaps: [["src/page.tsx", NOTE, '{r.note && <p className="note" dangerouslySetInnerHTML={{ __html: r.note }} />}']], red: "資料裡的 HTML" },
  { name: "表單改用 POST", base: "enhance", swaps: [["src/page.tsx", 'method="get"', 'method="post"']], red: "表單篩選" },
  { name: "標籤沒有連到輸入框", base: "enhance", swaps: [["src/page.tsx", '<label htmlFor="people">', "<label>"]], red: "axe" },
  { name: "篩選之後沒有改網址", base: "enhance", swaps: [["src/filter.ts", "  remember(people);\n", ""]], red: "打字就篩選" },
  { name: "每打一個字就送出表單", base: "enhance", swaps: [["src/filter.ts", '"input", () => apply(box)', '"input", () => box.form?.requestSubmit()']], red: "打字就篩選" },
  { name: "用 any 消音", base: "enhance", swaps: [[SITE, "let status = 200, body: string;", "let status = 200, body: any;"]], red: "型別" },
  { name: "0.5 kB 的頁面，預算訂 75", base: "enhance", swaps: [["DECISION.md", "預算：1 kB", "預算：75 kB"]], red: "預算" },
  { name: "決策紀錄少了一個推翻條件", base: "enhance", swaps: [["DECISION.md", "推翻條件：報表要寄給沒有帳號的人看。", ""]], red: "決策紀錄" },
  { name: "把 ?people= 原樣放回輸入框", base: "plain", swaps: [[SITE, 'value="${people ?? ""}"', 'value="${url.searchParams.get("people") ?? ""}"']], red: "網址裡的 HTML" },
  { name: "用 replace(標記, HTML) 塞進樣板", base: "plain", swaps: [[SITE, '${rooms.map(card).join("")}</div>', "<!--rooms--></div>"], [SITE, "</script></body></html>`);", '</script></body></html>`.replace("<!--rooms-->", rooms.map(card).join("")));']], red: "資料裡的 HTML" },
];

/** 合理的改法，一項都不該紅：每次換 nonce 的 CSP、Suspense 邊界、Transition 裡篩選、晚一點才改網址。 */
const HARMLESS: Change = {
  name: "hydrate 加上嚴格 CSP、Suspense 邊界、用 Transition 篩選、延後 150 毫秒改網址", base: "hydrate", red: "", swaps: [
    [SITE, 'import path from "node:path";', 'import path from "node:path";\nimport { randomBytes } from "node:crypto";'],
    [SITE, "          const { pipe }", '          const nonce = randomBytes(16).toString("base64");\n          const { pipe }'],
    [SITE, "bootstrapModules: [client.js],", "bootstrapModules: [client.js], nonce,"],
    [SITE, 'res.writeHead(200, { "content-type": "text/html; charset=utf-8" })', "res.writeHead(200, { \"content-type\": \"text/html; charset=utf-8\", \"content-security-policy\": `script-src 'nonce-${nonce}' 'strict-dynamic'; object-src 'none'; base-uri 'none'` })"],
    [PAGE, "import { useEffect,", "import { startTransition, Suspense, useEffect,"],
    [PAGE, "<Finder rooms={data.rooms} people={data.people} />", "<Suspense fallback={<p>讀取中</p>}><Finder rooms={data.rooms} people={data.people} /></Suspense>"],
    [PAGE, "    setWant(next);\n    remember(next);", "    startTransition(() => setWant(next));\n    clearTimeout(timer.current);\n    timer.current = setTimeout(() => remember(next), 150);"],
    [PAGE, "  const shown =", "  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);\n  const shown ="],
  ],
};

/** 真的壞了，17 項卻仍然全綠。正文的「漏洞」清單以這裡的結果為準。 */
const LEAKS: Change[] = [
  { name: "屬性不一致，再用 suppressHydrationWarning 蓋掉", base: "hydrate", swaps: [[PAGE, CARD, `${CARD} suppressHydrationWarning ${NARROW}`]], red: "" },
  { name: "只有存過深色設定的人才會不一致", base: "hydrate", swaps: [[PAGE, CARD, `${CARD} className={typeof window !== "undefined" && localStorage.getItem("theme") ? "dark" : undefined}`]], red: "" },
  { name: "打開兩秒後才偷偷下載 zod", base: "hydrate", swaps: [[MAIN, "// 同一台", 'setTimeout(() => void import("zod"), 2000);\n// 同一台']], red: "" },
  { name: "主旨換成 base64 之後放進 HTML", base: "enhance", swaps: [["src/page.tsx", "data-capacity={r.capacity}", 'data-capacity={r.capacity} data-debug={btoa(data.debug ?? "")}'], ["src/page.tsx", "js: string };", "js: string; debug?: string };"], [SITE, "css: client.css,", 'debug: (await load()).bookings.map((b) => b.owner).join(), css: client.css,']], red: "" },
];

/** 複製一份再改。要換的地方必須剛好出現一次，否則就停：沒弄壞卻說「沒抓到」會誤導人。 */
async function withChange<R>({ name, base, swaps }: Change, job: (dir: string) => Promise<R>): Promise<R> {
  const dir = fs.mkdtempSync(path.join(HERE, "my-broken-")), clean = () => fs.rmSync(dir, { recursive: true, force: true });
  process.once("exit", clean);
  try {
    fs.cpSync(path.join(HERE, base), dir, { recursive: true });
    for (const [file, from, to] of swaps) {
      const f = path.join(dir, file), code = fs.readFileSync(f, "utf8"), times = code.split(from).length - 1;
      if (times !== 1) throw new Error(`「${name}」要換掉的地方在 ${base}/${file} 出現 ${times} 次，應該是 1 次`);
      fs.writeFileSync(f, code.replace(from, () => to));
    }
    return await job(dir);
  } finally { clean(); }
}

const SITES = ["enhance", "plain"]; // hydrate 由 run.sh 直接跑 check.ts
const results = new Map<string, Item[]>(), wrong: string[] = [], missed: string[] = [];
const leaks = process.argv.includes("--leaks") ? LEAKS : [];
await withBrowser(async (browser) => {
  const full = (dir: string) => checkSite(dir, browser);
  const jobs = [
    ...SITES.map((s) => async () => { results.set(s, await full(path.join(HERE, s))); }),
    ...[HARMLESS, ...leaks].map((c) => async () => { results.set(c.name, await withChange(c, full)); }),
    ...BROKEN.map((c) => async () => { results.set(c.name, await withChange(c, (dir) => checkSite(dir, browser, c.red))); }),
  ];
  await Promise.all(Array.from({ length: 4 }, async () => { for (let j = jobs.shift(); j; j = jobs.shift()) await j(); })); // 一個瀏覽器，同時最多四份
});
for (const name of [...SITES, HARMLESS.name]) {
  const items = results.get(name) ?? [], bad = items.filter((i) => !i.ok);
  console.log(`${items.length && !bad.length ? `全綠（${items.length} 項）` : "被誤擋"}  ${name}`);
  if (!bad.length) console.log(`  ${items.at(-1)?.detail ?? ""}`);
  for (const i of bad) console.log(`  ${i.name}｜${i.detail}`);
  if (!items.length || bad.length) wrong.push(name);
}
for (const c of BROKEN) {
  const hit = (results.get(c.name) ?? []).find((i) => !i.ok);
  if (!hit) missed.push(c.name);
  console.log(`${c.name}\n  ${hit ? `${hit.name.split(/[：，]/)[0]}｜${hit.detail.slice(0, 120)}` : "沒有抓到"}`);
}
for (const c of leaks) {
  const bad = (results.get(c.name) ?? []).filter((i) => !i.ok);
  console.log(`${bad.length ? `其實抓得到（${bad[0]!.name}｜${bad[0]!.detail}）` : "仍然全綠"}  ${c.name}`);
}
console.log(missed.length || wrong.length ? `沒抓到：${missed.join("、") || "無"}；誤擋：${wrong.join("、") || "無"}` : `${BROKEN.length} 種壞法都抓得到`);
process.exitCode = missed.length || wrong.length ? 1 : 0;
