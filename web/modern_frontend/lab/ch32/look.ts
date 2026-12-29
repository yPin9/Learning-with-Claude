// 1. Flight 逐行看；2. 哪些東西沒有送到瀏覽器；3. 和純瀏覽器版比大小與每次換日期的傳輸量。
import { gzipSync } from "node:zlib";
import { start } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";
import { buildRsc } from "../tools/rsc.ts";

const rsc = await buildRsc("app", ["ch32/rsc"]);
const flight = async (date: string) => (await rsc.fetch(new Request(`http://x/_.rsc?date=${date}`))).text();
const first = await flight("2026-12-02");
console.log(first.trim());

const spa = await buildApp({ overlays: ["ch32/client"] });
const { readFileSync } = await import("node:fs");
const js = (files: string[]) => files.filter((s) => s.length).join("\n");
const inRsc = js([...rsc.client].filter(([n]) => n.endsWith(".js")).map(([, c]) => c));
const inSpa = js(spa.assets.filter((a) => a.name.endsWith(".js")).map((a) => readFileSync(`${spa.dir}/${a.name}`, "utf8")));
if (inRsc.length < 1e4 || inSpa.length < 1e4) throw new Error("瀏覽器端程式太小，量測無效");
console.log("\n瀏覽器收到的程式裡有沒有｜RSC 版｜純瀏覽器版");
for (const [name, mark] of [["報表的程式", "會議室使用率"], ["zod", "invalid_type"], ["資料庫連線字串", "postgres://"], ["搜尋框", "找會議室"]] as const)
  console.log(`${name}｜${inRsc.includes(mark) ? "有" : "沒有"}｜${inSpa.includes(mark) ? "有" : "沒有"}`);
const size = (s: string) => `${(gzipSync(s).length / 1000).toFixed(1)} kB`;
console.log(`JavaScript（gzip）｜${size(inRsc)}｜${size(inSpa)}`);

// 把報表真的切出去再打包一次。首頁只算 index.html 一開始就會載入的那個檔。
const lite = await buildApp({ overlays: ["ch32/client", "ch32/split"] });
const parts = lite.assets.filter((a) => a.name.endsWith(".js")).map((a) => ({ name: a.name, code: readFileSync(`${lite.dir}/${a.name}`, "utf8") }));
const home = parts.filter((p) => !p.name.includes("report")), later = parts.filter((p) => p.name.includes("report"));
if (home.length !== 1 || later.length !== 1 || home[0]!.code.includes("會議室使用率")) throw new Error("報表沒有真的切出去，量測無效");
console.log(`純瀏覽器版切出報表，首頁｜｜${size(home[0]!.code)}`);
console.log(`純瀏覽器版切出報表，按下才下載｜｜${size(later[0]!.code)}`);
lite.cleanup();

const api = await start();
const get = async (p: string) => (await fetch(api.url + p)).text();
const next = await flight("2026-12-03"), json = await get("/api/bookings?date=2026-12-03");
await api.close();
console.log(`換到隔天要收（未壓縮）｜${Buffer.byteLength(next)} 位元組｜${Buffer.byteLength(json)} 位元組`);
if (/postgres:\/\/|invalid_type|會議室使用率/.test(inRsc)) throw new Error("伺服器的東西跑到瀏覽器了");
rsc.cleanup(); spa.cleanup();
