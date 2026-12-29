import { hydrateRoot } from "react-dom/client";
import { App } from "./App.tsx";

hydrateRoot(document, <App />);
document.documentElement.dataset.shell = "yes";
