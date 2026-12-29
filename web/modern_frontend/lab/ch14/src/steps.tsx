// 計數器、清理順序與「放在 if 裡的 hook」。每件事都寫進 window.log，讓腳本讀。
import { useEffect, useState } from "../mini/react.ts";

declare global { var log: string[]; }
globalThis.log = [];

export function Counter() {
  const [n, setN] = useState(0);
  log.push(`渲染 ${n}`);
  return (
    <p>
      <output>{n}</output>
      <button type="button" onClick={() => { setN(n + 1); setN(n + 1); setN(n + 1); }}>值 ×3</button>
      <button type="button" onClick={() => { setN((x) => x + 1); setN((x) => x + 1); setN((x) => x + 1); }}>函式 ×3</button>
      <button type="button" onClick={() => setN(0)}>歸零</button>
    </p>
  );
}

function Watch({ name, date, children }: { name: string; date: string; children?: React.ReactNode }) {
  useEffect(() => {
    log.push(`連線 ${name} ${date}`);
    return () => log.push(`斷線 ${name} ${date}`);
  }, [name, date]);
  useEffect(() => { log.push(`每次都跑 ${name}`); });
  return <div>{children}</div>;
}

export function Effects() {
  const [day, setDay] = useState(2), [open, setOpen] = useState(true), [, again] = useState(0);
  return (
    <>
      <button type="button" onClick={() => again((x) => x + 1)}>重畫</button>
      <button type="button" onClick={() => setDay((d) => d + 1)}>換一天</button>
      <button type="button" onClick={() => setOpen(false)}>關掉</button>
      {open && <Watch name="外層" date={`12/${day}`}><Watch name="內層" date={`12/${day}`} /></Watch>}
    </>
  );
}

/** 故意寫錯：第一個 hook 只在「替別人訂」時呼叫。 */
export function Conditional() {
  const [proxy, setProxy] = useState(true);
  let bookedFor = "";
  // oxlint-disable-next-line react/rules-of-hooks -- 示範用
  if (proxy) [bookedFor] = useState("Kevin");
  const [room] = useState("Tokyo");
  const [title] = useState("客戶簡報");
  return (
    <p>
      <button type="button" onClick={() => setProxy(false)}>改成自己訂</button>
      <output>{`會議室 ${room}、主旨 ${title}${bookedFor && `、替 ${bookedFor}`}`}</output>
    </p>
  );
}
