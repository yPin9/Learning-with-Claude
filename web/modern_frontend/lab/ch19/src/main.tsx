import { startTransition, useState } from "react";
import { createRoot } from "react-dom/client";
import { cssNow, useCss } from "./css.ts";
import "./page.css";

const how = new URLSearchParams(location.search).get("how") ?? "";
/** 每一列都假裝自己要算 1 毫秒，React 才會把整批渲染分成很多段。 */
function work() { const end = performance.now() + 1; while (performance.now() < end); }

const width = (n: number) => ({ width: `${n}px`, background: "teal" });
function Now({ n }: { n: number }) { work(); return <i className={cssNow(width(n))} />; }
function Hook({ n }: { n: number }) { work(); return <i className={useCss(width(n))} />; }
function Static({ n }: { n: number }) { work(); return <i className="bar" style={{ width: n }} />; }
/** React 19 內建的做法：<style> 給 href 和 precedence，React 會搬進 <head>，同一個 href 只留一份。 */
function Native({ n }: { n: number }) {
  work();
  return <><style href={`w${n}`} precedence="low">{`.w${n} { width: ${n}px; background: teal }`}</style><i className={`w${n}`} /></>;
}
const Bar = { now: Now, hook: Hook, native: Native, static: Static }[how] ?? Static;

function Page() {
  const [open, setOpen] = useState(false), [value, setValue] = useState(100);
  return (
    <>
      <button type="button" onClick={() => startTransition(() => setOpen(true))}>打開</button>
      <input type="range" min={0} max={400} value={value} onChange={(e) => setValue(Number(e.target.value))} />
      <p id="one"><Bar n={value} /></p>
      <p id="old">{Array.from({ length: 2000 }, (_, i) => <b key={i}>字</b>)}</p>
      <p id="many">{open && Array.from({ length: 200 }, (_, i) => <Bar key={i} n={i + 500} />)}</p>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<Page />); // index.html 裡一定有 #root
