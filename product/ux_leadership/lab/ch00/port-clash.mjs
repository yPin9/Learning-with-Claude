import { start } from "../app/server.mjs";
const a = await start({ port: 0 });
const port = Number(new URL(a.url).port);
try { await start({ port }); } catch (e) { console.log(e.code, "：這個埠已經有人在用"); }
await a.close();
