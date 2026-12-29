// 自己動手看：node practice-f/play.ts practice-f/my-site
// 想要存檔就重開：node --watch-path=practice-f/my-site practice-f/play.ts practice-f/my-site
import "../ch31/env.ts";
import { start } from "../server/api.ts";
import { demo } from "./data.ts";
import { openSite } from "./open.ts";

for (const signal of ["SIGINT", "SIGTERM"] as const) process.once(signal, () => process.exit()); // 正常結束才會清掉暫存檔
const site = await openSite(process.argv[2], { mode: "production", load: async () => demo() });
const server = await start({ port: 8736, ...site });
console.log(`介紹頁：${server.url}/rooms（Ctrl-C 結束）`);
