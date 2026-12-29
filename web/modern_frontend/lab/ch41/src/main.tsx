import { createRoot } from "react-dom/client";
import { WAYS, type Way } from "./ways.tsx";

declare global {
  var ran: string[] | undefined; // 實驗用的無害記號：外來的字串如果被當成程式執行，就會留下一筆
  var show: (way: Way, value: string) => void;
}
const root = createRoot(document.getElementById("root")!, { onUncaughtError: (e) => console.warn("元件丟出例外", String(e)) });
globalThis.show = (way, value) => {
  const Component = WAYS[way];
  root.render(<Component value={value} />);
};
