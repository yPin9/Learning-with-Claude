import { createRoot } from "react-dom/client";
import { Cancel } from "./Cancel.tsx";
import { Three } from "./Three.tsx";

createRoot(document.getElementById("root")!).render(location.pathname === "/cancel" ? <Cancel /> : <Three />); // index.html 裡一定有 #root
