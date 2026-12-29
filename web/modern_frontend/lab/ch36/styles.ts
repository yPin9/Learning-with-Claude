// 同一件事（取消一筆預約）的四種測試，碰上兩次重構與三次改壞，各會怎麼反應。
import { check, finish } from "../tools/check.ts";
import { runTests } from "./run-tests.ts";

const CHANGES: [name: string, dir: string | null, broken: boolean][] = [
  ["沒有改", null, false],
  ["重構：換標籤、多包一層", "markup", false],
  ["重構：請求搬到別的模組", "move", false],
  ["改壞：取消後沒有重抓", "no-reload", true],
  ["改壞：請求的網址打錯", "wrong-url", true],
  ["改壞：按鈕變成 span", "not-button", true],
];
const STYLES = ["行為", "假造模組", "結構", "快照"];
const wrong: Record<string, number> = Object.fromEntries(STYLES.map((s) => [s, 0]));
const run = (dir: string | null) => runTests("ch36/styles", ["ch15/app", ...(dir ? [`ch36/changes/${dir}`] : [])]);
const results = [...(await Promise.all(CHANGES.slice(0, 3).map(([, d]) => run(d)))), ...(await Promise.all(CHANGES.slice(3).map(([, d]) => run(d))))];
for (const [i, [name, , broken]] of CHANGES.entries()) {
  const { cases } = results[i]!;
  const cells = STYLES.map((s) => {
    const found = cases.find((c) => c.name === s);
    if (!found) throw new Error(`${s} 沒有跑到`);
    const right = found.ok !== broken;
    if (!right) wrong[s]!++;
    return `${s} ${found.ok ? "綠" : "紅"}${right ? "" : broken ? "（漏掉）" : "（誤報）"}`;
  });
  console.log(`${name}\n  ${cells.join("　")}`);
}
console.log(`答錯次數：${STYLES.map((s) => `${s} ${wrong[s]}`).join("、")}`);
check("沒有改的時候四種都是綠的，行為那種全部答對", wrong["行為"] === 0);
finish();
