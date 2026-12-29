import { createRoot } from "react-dom/client";
import { Loop } from "./Loop.tsx";
import { Reach } from "./Reach.tsx";
import { Tear } from "./Tear.tsx";

const how = new URLSearchParams(location.search).get("how") ?? "";
const pages: Record<string, () => React.ReactNode> = {
  "/tear": () => <Tear how={how} />,
  "/loop": () => <Loop how={how} />,
};
const page = pages[location.pathname] ?? (() => <Reach />);
createRoot(document.getElementById("root")!).render(page()); // index.html 裡一定有 #root
