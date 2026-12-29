import { createRoot } from "react-dom/client";
import { App } from "./App.tsx";
import { install } from "./install.ts";
import "./style.css";

createRoot(document.getElementById("root")!).render(<App />);
void install().catch((e: unknown) => console.warn("service worker 沒有裝成", e)); // 沒裝成也照常能用
