import { rootOptions } from "./monitor.ts"; // 一定要排第一
import "./quiet.ts"; // 要在用到 zod 的模組之前
import { createRoot } from "react-dom/client";
import { App } from "./App.tsx";
import "./style.css";

createRoot(document.getElementById("root")!, rootOptions).render(<App />);
