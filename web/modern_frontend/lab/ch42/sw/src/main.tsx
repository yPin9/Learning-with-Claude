import { report, rootOptions } from "./monitor.ts"; // 一定要排第一
import { createRoot } from "react-dom/client";
import { App } from "./App.tsx";
import { install } from "./install.ts";
import "./style.css";

createRoot(document.getElementById("root")!, rootOptions).render(<App />);
void install().catch((e: unknown) => report("handled", e)); // 沒裝成也照常能用，但要有人知道
