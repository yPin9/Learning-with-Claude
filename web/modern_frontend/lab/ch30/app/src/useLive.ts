import { useEffect, useEffectEvent } from "react";
import { subscribe } from "./live.ts";

export function useLive(_date: string, onChange: () => void): void {
  const changed = useEffectEvent(onChange); // 呼叫時才去拿最新的 onChange（Ch 17）
  useEffect(() => subscribe(() => changed()), []);
}
