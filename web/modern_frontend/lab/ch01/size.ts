// 使用者下載的 JavaScript，是誰的？打包三個版本，用減法算。
import { buildApp, kb } from "../tools/build.ts";

async function js(opts: Parameters<typeof buildApp>[0]): Promise<number> {
  const b = await buildApp(opts);
  b.cleanup();
  const n = b.assets.filter((a) => a.name.endsWith(".js")).reduce((s, a) => s + a.gzip, 0);
  if (!n) throw new Error("沒有任何 JavaScript，量測無效");
  return n;
}
const empty = await js({ root: "ch01/empty" });
const noReport = await js({ overlays: ["ch01/noreport"] });
const full = await js({});
const line = (name: string, n: number) => console.log(`${kb(n).padStart(8)}  ${"█".repeat(Math.round(n / 2000))} ${name}`);
console.log("gzip 後的 JavaScript");
line("React", empty);
line("我們的程式", noReport - empty);
line("報表與 zod", full - noReport);
line("合計", full);
