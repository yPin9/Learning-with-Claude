// 五列清單與幾個動作。網址 /list?key=id|index|none 決定 key 怎麼給。
import { createRoot } from "../mini/react.ts";

const START = ["甲", "乙", "丙", "丁", "戊"];
const ACTIONS: Record<string, (rows: string[]) => string[]> = {
  插到最前面: (r) => ["新", ...r],
  加到最後面: (r) => [...r, "新"],
  刪掉第一列: (r) => r.slice(1),
  最後一列移到最前: (r) => [...r.slice(-1), ...r.slice(0, -1)],
  第一列移到最後: (r) => [...r.slice(1), ...r.slice(0, 1)],
  沒有改變: (r) => [...r],
};

export function showList(container: HTMLElement, how: string | null): void {
  const root = createRoot(container);
  let rows = START; // 還沒有 hooks，狀態先放在外面
  const keyed = (text: string, i: number) => {
    if (how === "none") return <li>{text}</li>; // oxlint-disable-line react/jsx-key
    return <li key={how === "index" ? i : text}>{text}</li>;
  };
  function draw(next: string[]): void {
    rows = next;
    root.render(
      <>
        {Object.entries(ACTIONS).map(([name, act]) => <button key={name} type="button" onClick={() => draw(act(rows))}>{name}</button>)}
        <button type="button" onClick={() => draw(START)}>還原</button>
        <ul>{rows.map(keyed)}</ul>
      </>,
    );
  }
  draw(rows);
}
