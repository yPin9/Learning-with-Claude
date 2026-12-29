// 用要上線的檔案和政策開一台，自己操作看看。用法：node final/play.ts final/my-board　停下來按 Ctrl+C
import path from "node:path";
import { pathToFileURL } from "node:url";
import { start } from "../server/api.ts";
import { open } from "./board.ts";
import type { MakeRelease } from "./contract.ts";

const work = open(process.argv[2]);
const { release } = (await import(pathToFileURL(path.join(work.dir, "release.ts")).href)) as { release: MakeRelease }; // contract.ts 規定的匯出
const r = await release({ root: work.root });
const server = await start({ publicDir: r.dir, csp: r.csp, latency: 200, ...(r.handler && { handler: r.handler }) });
console.log(`${server.url}\n改別人的那一半：curl -X PATCH -H 'x-user: yijun' -d '{"start":"17:00","end":"18:30"}' ${server.url}/api/bookings/6`);
process.once("SIGINT", () => { void server.close().then(() => { r.cleanup(); work.cleanup(); process.exit(0); }); });
