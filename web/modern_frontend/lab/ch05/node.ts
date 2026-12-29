// 在 Node 裡看模組的三個性質：執行順序、即時綁定、循環匯入。
import { spawnSync } from "node:child_process";

const here = import.meta.dirname;
/** 開一個新的 Node 執行一小段程式，回傳它印的東西；失敗時回傳錯誤那一行。 */
function run(code: string): string {
  const r = spawnSync(process.execPath, ["--input-type=module", "-e", code], { cwd: here, encoding: "utf8" });
  if (r.status === 0) return r.stdout.trim().split("\n").join(" → ");
  return r.stderr.split("\n").find((l) => /Error/.test(l))?.trim() ?? `結束碼 ${r.status}`;
}
console.log(`執行順序：${run(`await import("./binding/order-main.mjs")`)}`);
const print = `console.log("加之前", m.count); m.add(); console.log("加之後", m.count);`;
console.log(`ESM：${run(`import * as m from "./binding/count.mjs"; ${print}`)}`);
console.log(`CommonJS：${run(`import m from "./binding/count.cjs"; ${print}`)}`);
console.log(`從外面改匯入的值：${run(`import { count } from "./binding/count.mjs"; count = 5;`)}`);
console.log(`循環，用到時才讀：${run(`import { sample } from "./cycle/room.js"; console.log(sample());`)}`);
console.log(`循環，載入時就讀：${run(`import { sample } from "./cycle/room-eager.js"; console.log(sample());`)}`);
console.log(`同樣兩個檔，先匯入另一個：${run(`import { describeBooking } from "./cycle/booking-eager.js"; console.log(describeBooking("週會", "Taipei"));`)}`);
console.log(`名稱打錯：${run(`import { ad } from "./binding/count.mjs";`)}`);
