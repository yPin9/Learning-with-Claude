// 差分測試的 node 端：一行一個 JSON 請求進來，一行一個 JSON 回應出去，行程一直開著。
//   node driver.ts <模組檔> [--lossy]
// 請求：{"total": "1001", "n": 3}，或給 allocate 的 {"total": "1001", "weights": [1, 1, 1]}（total 用字串傳，避免超過 2^53 的整數在 JSON.parse 時失真）
// 回應：{"ok": ["335", "333", "333"]} 或 {"err": "RangeError"}
// 數字一律轉成字串回傳，並保留 -0 與 NaN；--lossy 改用「天真」的 JSON 數字來回，示範傳輸層怎麼藏住差異。
import { createInterface } from "node:readline";
import { pathToFileURL } from "node:url";

const [modPath, flag] = process.argv.slice(2);
const lossy = flag === "--lossy";
const { split, allocate } = await import(pathToFileURL(modPath).href);
const big = modPath.includes("bigint");

const show = (x: number | bigint): string =>
  typeof x === "bigint" ? x.toString() : Object.is(x, -0) ? "-0" : String(x);

for await (const line of createInterface({ input: process.stdin })) {
  const req = JSON.parse(line);
  let res: object;
  try {
    const total = lossy ? Number(req.total) : req.total;  // lossy：total 先變成 JS number
    const out = req.weights ? allocate(Number(total), req.weights)   // {"total": "...", "weights": [...]}
      : big ? split(BigInt(total), BigInt(req.n)) : split(Number(total), req.n);
    res = lossy ? { ok: out.map(Number) } : { ok: out.map(show) };  // lossy：直接 JSON 化 number
  } catch (e) {
    res = { err: (e as Error).name };
  }
  process.stdout.write(JSON.stringify(res) + "\n");
}
