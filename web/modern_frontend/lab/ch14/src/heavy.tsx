// 300 列，每列故意算 1 毫秒。網址 /heavy?mode=… 決定怎麼更新。
import { useEffect, useState } from "../mini/react.ts";
import { update } from "./update.ts";

type Lab = { rows: number; commits: number; tap: string; frames: number; ms: number };
declare global { var lab: Lab; }
globalThis.lab = { rows: 0, commits: 0, tap: "", frames: 0, ms: 0 };
const ROWS = 300;

/* oxlint-disable react/purity, react/immutability -- 刻意在渲染裡計時與計數，正式程式不要這樣寫 */
function Row({ i, version }: { i: number; version: number }) {
  const end = performance.now() + 1;
  while (performance.now() < end); // 假裝這列很難算
  lab.rows++;
  return <li data-i={i}>第 {version} 版</li>;
}
/* oxlint-enable */

export function Heavy({ mode }: { mode: string }) {
  const [version, setVersion] = useState(1);
  useEffect(() => { lab.commits++; }, [version]);
  function start(): void {
    const t = performance.now(), from = version;
    lab = { rows: 0, commits: 0, tap: "", frames: 0, ms: 0 };
    const tick = () => { if (document.querySelector(`[data-i="${ROWS - 1}"]`)!.textContent === `第 ${from} 版`) { lab.frames++; requestAnimationFrame(tick); } else lab.ms = performance.now() - t; };
    requestAnimationFrame(tick);
    update(mode, () => setVersion((v) => v + 1));
  }
  return (
    <>
      <button type="button" id="start" onClick={start}>全部重算</button>
      <button type="button" id="again" onClick={() => update(mode, () => setVersion((v) => v + 1))}>再更新一次</button>
      <button type="button" id="tap" onClick={() => {
        const text = (i: number) => document.querySelector(`[data-i="${i}"]`)!.textContent;
        lab.tap = `做到第 ${lab.rows} 列時處理，畫面首列「${text(0)}」、末列「${text(ROWS - 1)}」`;
      }}>點我</button>
      <ul>{Array.from({ length: ROWS }, (_, i) => <Row key={i} i={i} version={version} />)}</ul>
    </>
  );
}
