import { createRoot } from "react-dom/client";
import { Reset } from "./Reset.tsx";
import { Twice } from "./Twice.tsx";

const how = new URLSearchParams(location.search).get("how") ?? "";
createRoot(document.getElementById("root")!).render(location.pathname === "/twice" ? <Twice how={how} /> : <Reset how={how} />); // index.html 裡一定有 #root
