import { useEffect } from "react";

export function useLive(date: string, onChange: () => void): void {
  useEffect(() => {
    const source = new EventSource("/api/events");
    source.addEventListener("change", onChange);
    return () => source.close(); // 第一步：只補清理
  }, [date, onChange]);
}
