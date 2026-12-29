import { flushSync } from "react-dom";
import { createRoot } from "react-dom/client";
import { View } from "./pages.tsx";
import { start } from "./router.ts";

const root = createRoot(document.getElementById("root")!); // index.html 裡一定有 #root
// 立刻提交：路由接著要處理捲動，那時新內容得已經在畫面上。
start((screen) => flushSync(() => root.render(<View screen={screen} />)));
