// 兩種 effect 和瀏覽器繪製的先後。
import { startTransition, useEffect, useLayoutEffect, useRef, useState } from "react";

const slow = (ms: number) => { const end = performance.now() + ms; while (performance.now() < end); };

/** busy：渲染故意花多少毫秒。微任務的記號用來判斷 effect 是不是和提交同一口氣做完。 */
export function Order({ busy }: { busy: number }) {
  const [n, setN] = useState(0);
  const add = () => setN((x) => x + 1);
  slow(busy);
  useLayoutEffect(() => {
    performance.mark(`layout effect ${n}`);
    queueMicrotask(() => performance.mark(`微任務 ${n}`));
  }, [n]);
  useEffect(() => { performance.mark(`effect ${n}`); }, [n]);
  return (
    <>
      <output>{n}</output>
      <button type="button" onClick={add}>點擊</button>
      <button type="button" onClick={() => setTimeout(add, 50)}>計時器</button>
      <button type="button" onClick={() => startTransition(add)}>Transition</button>
    </>
  );
}

/** 提示框要先畫出來才知道多寬，才能算位置。量的動作故意花 30 毫秒。 */
export function Tip({ layout }: { layout: boolean }) {
  const [open, setOpen] = useState(false), [left, setLeft] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const place = () => {
    if (!box.current) return;
    slow(30);
    setLeft(200 - box.current.offsetWidth / 2);
  };
  useLayoutEffect(() => { if (open && layout) place(); }, [open, layout]);
  useEffect(() => { if (open && !layout) place(); }, [open, layout]);
  return (
    <>
      <button type="button" onClick={() => { setOpen(!open); setLeft(0); }}>提示</button>
      {open && <div ref={box} id="tip" className="tip" style={{ left }}>Tokyo 12 人</div>}
    </>
  );
}
