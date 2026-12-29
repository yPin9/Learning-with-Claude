// 畫面都對，但多做了幾次？三份實作各數一次元件執行次數。
import path from "node:path";
import { load } from "./check.ts";
import { kit } from "./tests.ts";

const HERE = import.meta.dirname;
const table: Record<string, string[]> = {};
for (const target of [path.join(HERE, "solution"), path.join(HERE, "alt"), "react"]) {
  const api = await load(target), { jsx, createContext, memo, useContext, useState } = api;
  const Theme = createContext("?");
  const add = async (name: string, run: (k: ReturnType<typeof kit>) => Promise<void>) => {
    const k = kit(api);
    await run(k);
    const line = Object.entries(k.runs).map(([n, times]) => `${n} ${times}`).join("、") || "0";
    (table[name] ??= []).push(line);
  };
  const clear = (k: ReturnType<typeof kit>) => { for (const name of Object.keys(k.runs)) k.runs[name] = 0; };

  await add("memo 底下的 Counter 按一下", async (k) => {
    const Counter = () => { const [n, setN] = useState(0); k.hit("Counter"); return jsx("button", { onClick: () => setN((x) => x + 1), children: n }); };
    const Leaf = () => { k.hit("Leaf"); return "葉"; };
    const Row = memo(() => { k.hit("Row"); return [jsx(Leaf, {}, 1), jsx(Counter, {}, 2)]; });
    await k.show(jsx(Row, {}));
    clear(k);
    await k.press("button");
  });
  await add("context 換值，隔著 memo", async (k) => {
    const Reader = () => { k.hit("Reader"); return useContext(Theme); };
    const Middle = memo(() => { k.hit("Middle"); return jsx(Reader, {}); });
    await k.show(jsx(Theme, { value: "亮", children: jsx(Middle, {}) }));
    clear(k);
    await k.show(jsx(Theme, { value: "暗", children: jsx(Middle, {}) }));
  });
  await add("外層換值，Reader 讀的是內層", async (k) => {
    const Reader = () => { k.hit("Reader"); return useContext(Theme); };
    const Island = memo(() => { k.hit("Island"); return jsx(Theme, { value: "固定", children: jsx(Reader, {}) }); });
    await k.show(jsx(Theme, { value: "亮", children: jsx(Island, {}) }));
    clear(k);
    await k.show(jsx(Theme, { value: "暗", children: jsx(Island, {}) }));
  });
}
for (const [name, lines] of Object.entries(table)) console.log(`${name}\n  參考解答    ${lines[0]}\n  另一種寫法  ${lines[1]}\n  真的 React  ${lines[2]}`);
process.exit();
