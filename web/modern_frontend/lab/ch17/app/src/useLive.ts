import { useEffect, useEffectEvent } from "react";

/** 有人改了預約就呼叫 onChange。整個畫面共用一條連線，和看哪一天無關。 */
export function useLive(_date: string, onChange: () => void): void {
  const changed = useEffectEvent(onChange); // 呼叫時才去拿最新的 onChange
  useEffect(() => {
    const source = new EventSource("/api/events");
    source.addEventListener("change", () => changed());
    return () => source.close();
  }, []);
}
