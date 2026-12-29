import { createRoot } from "react-dom/client";
import { App } from "./App.tsx";
import "./ticker.ts";

createRoot(document.getElementById("root")!).render(<App />);
