// 給 lint.ts 用的樣本：四種寫錯的 effect。這個檔案不會被打包。
import { useEffect, useEffectEvent, useState } from "react";

export function MissingDep({ date, onChange }: { date: string; onChange: (d: string) => void }) {
  useEffect(() => { onChange(date); }, []);
  return null;
}
export function NewObject({ path }: { path: string }) {
  const options = { path };
  useEffect(() => {
    const source = new EventSource(options.path);
    return () => source.close();
  }, [options]);
  return null;
}
export function NoCleanup({ path }: { path: string }) {
  const [n, setN] = useState(0);
  useEffect(() => {
    const source = new EventSource(path);
    source.addEventListener("change", () => setN((x) => x + 1));
  }, [path]);
  return <output>{n}</output>;
}
export function EventInDeps({ onChange }: { onChange: () => void }) {
  const changed = useEffectEvent(onChange);
  useEffect(() => { changed(); }, [changed]);
  return null;
}
