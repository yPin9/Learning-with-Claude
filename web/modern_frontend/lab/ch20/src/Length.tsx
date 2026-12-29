// 會議長度：可以受控，也可以不受控。Copy 是常見的錯誤寫法。
import { useState } from "react";
import { useControllable } from "./useControllable.ts";

type Props = { value?: number | undefined; defaultValue?: number; onChange?: (n: number) => void };
type ViewProps = { value: number; pick: (n: number) => void };
const View = ({ value, pick }: ViewProps) => (
  <div role="group" aria-label="會議長度">
    {[30, 60, 90].map((n) => <button key={n} type="button" aria-pressed={n === value} onClick={() => pick(n)}>{n} 分</button>)}
  </div>
);

export function Length({ value, defaultValue = 30, onChange }: Props) {
  const [now, set] = useControllable({ value, defaultValue, onChange });
  return <View value={now} pick={set} />;
}

/** 把 value 抄進自己的 state：外面拒絕或改變時，畫面不會跟。 */
export function Copy({ value, defaultValue = 30, onChange }: Props) {
  const [now, setNow] = useState(value ?? defaultValue);
  return <View value={now} pick={(n) => { setNow(n); onChange?.(n); }} />;
}
