// 檢查器自己可靠嗎？把參考解答逐一弄壞，每一種都要變紅；另一種合理的寫法則要全綠。
import { execFile } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const HERE = import.meta.dirname;
const answer = fs.readFileSync(path.join(HERE, "solution/react.ts"), "utf8");
const BREAKS: [name: string, from: string, to: string][] = [
  ["跳過前不看底下的更新", "if (fiber.hooks.some((h) => h.queue.length > 0)) return true;", ""],
  ["跳過前不看 context", "for (const [context, value] of fiber.reads) if (!Object.is(value, read(context, fiber))) return true;", ""],
  ["孩子沒有指回新的父節點", "for (const kid of kids(fiber)) kid.parent = fiber;", ""],
  ["跳過時忘記帶走 hooks", "  fiber.hooks = old.hooks;\n", ""],
  ["跳過之後還是往下走", "  if (!reuse(fiber)) {", "  reuse(fiber); if (fiber.reused && fiber.child) return fiber.child;\n  if (!fiber.reused) {"],
  ["提交時照常走進沿用的子樹", "if (fiber.reused) { // 裡面都不用改", "if (!parent) { // 裡面都不用改"],
  ["沿用的子樹沒有跟著搬", "if (move) parent.insertBefore(dom, before); before = dom;", "before = dom;"],
  ["沒有告訴左邊的兄弟插在哪裡", "before = dom; }\n    return before;", "}\n    return before;"],
  ["只比新的 props 有哪些欄位", "names.length === Object.keys(b).length && names.every((n) => Object.hasOwn(b, n) && ", "Object.keys(b).every((n) => "],
  ["用 === 比 props", "Object.is(a[n], b[n])", "a[n] === b[n]"],
  ["從根往下找 Provider，用到最外層的", "for (let at: Fiber | null = from; at; at = at.parent) if (at.type === context) return at.props.value as T;", "let far: Fiber | null = null; for (let at: Fiber | null = from; at; at = at.parent) if (at.type === context) far = at; if (far) return far.props.value as T;"],
  ["useMemo 不看依賴", "if (last && sameDeps(last.deps, deps)) return last.value;", "if (last) return last.value;"],
  ["useMemo 每次都重算", "if (last && sameDeps(last.deps, deps)) return last.value;", ""],
  ["沒有合併更新", "queueMicrotask(() => { root.batched = false; schedule(root); });", "root.batched = false; queueMicrotask(() => schedule(root));"],
  ["只有第一次會合併，旗標沒放下", "root.batched = false; schedule(root);", "schedule(root);"],
];

async function run(dir: string): Promise<{ status: number; red: string[] }> {
  return new Promise((done) => {
    execFile(process.execPath, [path.join(HERE, "check.ts"), dir], { timeout: 20_000 }, (error, out) =>
      done({ status: error ? 1 : 0, red: out.split("\n").filter((l) => l.startsWith("失敗")) }));
  });
}
async function broken(from: string, to: string): Promise<string[]> {
  const dir = fs.mkdtempSync(path.join(HERE, "my-broken-"));
  try {
    fs.writeFileSync(path.join(dir, "react.ts"), answer.replace(from, () => to));
    const { status, red } = await run(dir);
    return status ? red : [];
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
}

for (const [name, from] of BREAKS) if (!answer.includes(from)) throw new Error(`解答改過了，找不到「${name}」要換掉的那一段`);
let missed = 0;
for (let i = 0; i < BREAKS.length; i += 4) { // 一次四個
  const some = BREAKS.slice(i, i + 4), reds = await Promise.all(some.map(([, from, to]) => broken(from, to)));
  for (const [j, red] of reds.entries()) {
    if (red.length === 0) missed++;
    console.log(`${some[j]![0]}：${red.length} 項變紅`);
    for (const l of red) console.log(`  ${l.slice(4, 104)}`);
  }
}
const other = await run(path.join(HERE, "alt"));
if (other.status !== 0) missed++;
console.log(`另一種寫法（alt/）：${other.status === 0 ? "全綠" : other.red.join("\n")}`);
console.log(missed ? `有 ${missed} 種結果不對` : `${BREAKS.length} 種壞法都抓得到，合理的寫法沒有被擋`);
process.exitCode = missed ? 1 : 0;
