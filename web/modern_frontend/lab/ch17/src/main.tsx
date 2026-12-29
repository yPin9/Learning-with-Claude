import { createRoot } from "react-dom/client";
import { Chain } from "./Chain.tsx";
import { Listen } from "./Listen.tsx";
import { Loop } from "./Loop.tsx";
import { Send } from "./Send.tsx";

const query = new URLSearchParams(location.search), fixed = query.has("fixed");
const pages: Record<string, () => React.ReactNode> = {
  "/loop": () => <Loop fixed={fixed} />,
  "/send": () => <Send fixed={fixed} />,
  "/chain": () => <Chain fixed={fixed} />,
};
const page = pages[location.pathname] ?? (() => <Listen how={query.get("how") ?? "event"} />);
createRoot(document.getElementById("root")!).render(page()); // index.html 裡一定有 #root
