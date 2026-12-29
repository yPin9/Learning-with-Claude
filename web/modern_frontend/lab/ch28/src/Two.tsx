// 兩個互不相干的 Transition：慢的要 800 毫秒，快的要 100 毫秒。
import { Suspense, use, useLayoutEffect, useState, useTransition } from "react";
import { note } from "./log.ts";

const promises = new Map<string, Promise<string>>();
function get(name: string, ms: number): Promise<string> {
  let p = promises.get(name);
  if (!p) promises.set(name, (p = new Promise((ok) => setTimeout(() => ok(name), ms))));
  return p;
}
function Panel({ id, ms }: { id: string; ms: number }) {
  const [step, setStep] = useState(0), [pending, start] = useTransition();
  return (
    <section>
      <button type="button" onClick={() => start(() => setStep(1))}>{id}</button>{pending && <em>更新中</em>}
      <Suspense fallback="讀取中"><Body text={step ? get(id, ms) : null} id={id} /></Suspense>
    </section>
  );
}
function Body({ text, id }: { text: Promise<string> | null; id: string }) {
  const value = text ? use(text) : "";
  useLayoutEffect(() => { if (value) note(`${id}｜${Math.round(performance.now())}`); }, [value, id]);
  return <p>{value || "舊的"}</p>;
}
export const Two = () => <><Panel id="慢" ms={800} /><Panel id="快" ms={100} /></>;
