import { useEffect, useEffectEvent } from "react";

export function useLive(_date: string, onChange: () => void): void {
  const changed = useEffectEvent(onChange);
  useEffect(() => {
    const source = new EventSource("/api/events");
    source.addEventListener("change", () => changed());
    return () => source.close();
  }, []);
}
