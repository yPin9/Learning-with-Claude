// 疊上前面各章的修改，確認只多解掉 FE-10。13 條全跑：node ch35/stack.ts --all
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { CASES } from "../tools/repro.ts";
import { stage } from "../tools/stage.ts";
import { initial, sum } from "./budget.ts";

const BASE = ["ch15/app", "ch16/app", "ch17/app", "ch18/app", "ch21/app", "ch22/app"];
const all = process.argv.includes("--all"); // 平常只跑四條，13 條全跑約 40 秒
for (const overlays of [BASE, [...BASE, "ch35/app"]]) {
  const built = await buildApp({ overlays });
  try {
    const left: string[] = [];
    for (const [id, c] of Object.entries(CASES)) {
      if (!all && !["FE-10", "FE-02", "FE-04", "FE-11"].includes(id)) continue;
      const r = await stage({ ...c.opts, built }, c.run);
      if (r.bad) left.push(id);
    }
    console.log(`${overlays.at(-1)}：首頁 ${sum(initial(built.dir)).toFixed(1)} kB，${all ? "13 條裡" : "抽查 4 條，"}仍重現 ${left.join("、") || "0 條"}`);
    if (overlays.at(-1) === "ch35/app") check("疊上去之後 FE-10 沒有重現", !left.includes("FE-10"));
  } finally { built.cleanup(); }
}
if (all) {
  const built = await buildApp({ overlays: [...BASE, "ch24/app", "ch25/app", "ch26/app", "ch27/app", "ch29/app", "ch35/app"] });
  console.log(`再疊上 Ch 24–29 的修改：首頁 ${sum(initial(built.dir)).toFixed(1)} kB`);
  built.cleanup();
}
finish();
