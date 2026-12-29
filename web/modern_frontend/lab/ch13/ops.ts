// 數「已經在頁面上的 DOM」被動了幾次。做法是包住會改 DOM 的幾個原生方法，兩個版本用同一把尺。
import { check, finish } from "../tools/check.ts";
import { both } from "./both.ts";

const COUNT = `
  const ops = globalThis.__ops = [];
  const wrap = (owner, name) => {
    const native = owner[name];
    owner[name] = function (...args) {
      if (this.isConnected) ops.push(name.startsWith("remove") ? "移除" : args[0].isConnected ? "搬動" : "插入");
      return native.apply(this, args);
    };
  };
  for (const name of ["insertBefore", "appendChild", "removeChild"]) wrap(Node.prototype, name);
  wrap(Element.prototype, "remove");
  for (const name of ["nodeValue", "textContent"]) {
    const { get, set } = Object.getOwnPropertyDescriptor(Node.prototype, name);
    Object.defineProperty(Node.prototype, name, { configurable: true, get, set(v) { if (this.isConnected) ops.push("改字"); set.call(this, v); } });
  }`;
const ACTIONS = ["插到最前面", "加到最後面", "刪掉第一列", "最後一列移到最前", "第一列移到最後", "沒有改變"];

const [mini, real] = await both("ch13", ["/list?key=id", "/list?key=none", "/list?key=index"], async ({ page }) => {
  const seen: string[] = [];
  for (const name of ACTIONS) {
    await page.getByRole("button", { name: "還原" }).click();
    await page.evaluate(() => { (globalThis as unknown as { __ops: string[] }).__ops.length = 0; });
    await page.getByRole("button", { name, exact: true }).click();
    await page.waitForTimeout(30);
    const ops = await page.evaluate(() => (globalThis as unknown as { __ops: string[] }).__ops);
    const kinds = Object.entries(Object.groupBy(ops, (x) => x)).map(([kind, all]) => `${kind} ${all!.length}`).sort();
    seen.push(kinds.join("、") || "0");
  }
  return seen;
}, COUNT);

const pad = (s: string, n: number) => s + " ".repeat(Math.max(1, n - [...s].reduce((w, c) => w + (c > "\u2000" ? 2 : 1), 0)));
console.log(pad("五列清單", 20) + pad("有 key（資料的 id）", 24) + "沒有 key");
ACTIONS.forEach((name, i) => console.log(pad(name, 20) + pad(mini[0]![i]!, 24) + mini[1]![i]!));
check("迷你版和真的 React 次數相同", JSON.stringify(mini) === JSON.stringify(real), `${ACTIONS.length * 3} 種情況`);
check("用索引當 key，等於沒有給 key", JSON.stringify(mini[2]) === JSON.stringify(mini[1]));
check("真的有數到操作", mini[0]![0] === "插入 1" && mini[1]![0] !== "0");
if (JSON.stringify(mini) !== JSON.stringify(real)) console.log(mini, real);
finish();
