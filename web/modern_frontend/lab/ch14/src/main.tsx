import { createRoot } from "../mini/react.ts";
import { App } from "./app.tsx";
import { Heavy } from "./heavy.tsx";
import { Conditional, Counter, Effects } from "./steps.tsx";
import "./style.css";

const mode = new URLSearchParams(location.search).get("mode") ?? "";
const pages: Record<string, () => React.ReactNode> = {
  "/counter": () => <Counter />,
  "/effects": () => <Effects />,
  "/conditional": () => <Conditional />,
  "/heavy": () => <Heavy mode={mode} />,
};
const container = document.getElementById("root")!; // index.html 裡一定有
const page = pages[location.pathname] ?? (() => <App />);
createRoot(container, mode === "block" ? { slice: Infinity } : {}).render(page());
