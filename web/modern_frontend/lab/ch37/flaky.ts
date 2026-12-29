// 每個不穩定的測試跑 20 次，修好再跑 20 次。
import { stripVTControlCharacters } from "node:util";
import { start } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { runPw } from "./run-pw.ts";

const N = 20, config = "--config=ch37/flaky.config.ts";
const built = await buildApp({ overlays: ["answers/fixed"] }), shared = await start({ publicDir: built.dir, latency: 60 });
const { cases } = await runPw([config], { SHARED_URL: shared.url });
await shared.close();
built.cleanup();
const firstTry = (list: typeof cases, title: string) => {
  const mine = list.filter((c) => c.title === title);
  if (mine.length !== N) throw new Error(`${title} 應該有 ${N} 次，實際 ${mine.length} 次`);
  return { ok: mine.filter((c) => c.attempts[0] === "passed").length, error: stripVTControlCharacters(mine.find((c) => c.error)?.error ?? "").split("\n")[0] };
};
for (const name of ["沒有等對東西", "太晚開始聽", "共用一份資料"]) {
  const a = firstTry(cases, `${name}｜原本`), b = firstTry(cases, `${name}｜修好`);
  check(name, a.ok < N && b.ok === N, `原本 ${a.ok}/${N}，修好 ${b.ok}/${N}\n      ${a.error}`);
}
const title = "連按兩次後一天，看到的是 12/4";
const v1 = await runPw([config, "product", "--retries=2"], { OVERLAYS: "" }), n = (s: string) => v1.cases.filter((c) => c.status === s).length;
const a = firstTry(v1.cases, title), b = firstTry(cases, title);
check(`產品的錯：${title}`, a.ok < N && b.ok === N, `v1 ${a.ok}/${N}，修正版 ${b.ok}/${N}`);
check("v1 開了重試 2 次，整批算通過", v1.code === 0 && n("flaky") > 0, `一次過 ${n("expected")}、重試才過 ${n("flaky")}、失敗 ${n("unexpected")}，結束代碼 ${v1.code}`);
finish();
