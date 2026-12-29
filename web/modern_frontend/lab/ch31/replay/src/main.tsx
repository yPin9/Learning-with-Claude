import { hydrateRoot } from "react-dom/client";
import { App, gate } from "./App.tsx";

globalThis.__log ??= [];
hydrateRoot(document, <App />);
Object.assign(globalThis, { __open: gate.resolve });
document.documentElement.dataset.shell = "yes";
