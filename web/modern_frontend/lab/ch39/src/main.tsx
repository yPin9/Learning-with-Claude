import { createRoot } from "react-dom/client";
import { Parent } from "./Fail.tsx";
import { Stale } from "./Stale.tsx";

createRoot(document.getElementById("root")!).render(location.pathname === "/stale" ? <Stale /> : <Parent />); // index.html 裡一定有 #root
