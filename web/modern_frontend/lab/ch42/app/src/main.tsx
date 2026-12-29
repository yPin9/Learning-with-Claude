import { rootOptions } from "./monitor.ts"; // 一定要排第一
import { createRoot } from "react-dom/client";
import { App } from "./App.tsx";
import "./style.css";

createRoot(document.getElementById("root")!, rootOptions).render(<App />);
