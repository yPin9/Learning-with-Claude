// 同一個訂閱，三種寫依賴的方式。父元件每次渲染都傳一個新的 onChange 進來，這很常見。
import { useEffect, useEffectEvent, useState } from "react";
import { note } from "./log.ts";

function listen(fn: () => void): () => void {
  const source = new EventSource("/api/events");
  source.addEventListener("change", fn);
  return () => source.close();
}
function useLying(onChange: () => void) {
  // oxlint-disable-next-line react/exhaustive-deps -- 示範：關掉警告，說自己沒有依賴
  useEffect(() => listen(onChange), []);
}
function useHonest(onChange: () => void) {
  useEffect(() => listen(onChange), [onChange]);
}
function useEvent(onChange: () => void) {
  const changed = useEffectEvent(onChange);
  useEffect(() => listen(() => changed()), []);
}
const hooks: Record<string, (fn: () => void) => void> = { lying: useLying, honest: useHonest, event: useEvent };

export function Listen({ how }: { how: string }) {
  const [day, setDay] = useState(2), [query, setQuery] = useState("");
  const useLive = hooks[how] ?? useEvent; // how 來自網址，同一次開頁不會變
  useLive(() => note(`重抓 12/${day}`));
  return (
    <>
      <button type="button" onClick={() => setDay(day + 1)}>後一天</button>
      <input value={query} onChange={(e) => setQuery(e.target.value)} />
      <output>{`12/${day} ${query}`}</output>
    </>
  );
}
