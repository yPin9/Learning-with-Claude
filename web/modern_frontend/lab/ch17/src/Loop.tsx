// 依賴是每次渲染都新建的物件，連上又會更新 state：連線、渲染、斷線、再連線，停不下來。
import { useEffect, useState } from "react";

export function Loop({ fixed }: { fixed: boolean }) {
  const [opened, setOpened] = useState(0);
  const path = "/api/events";
  const options = { path };
  const target = fixed ? path : options; // 字串比內容，物件比是不是同一個
  useEffect(() => {
    const source = new EventSource(typeof target === "string" ? target : target.path);
    source.addEventListener("open", () => setOpened((n) => n + 1));
    return () => source.close();
  }, [target]);
  return <output>連上 {opened} 次</output>;
}
