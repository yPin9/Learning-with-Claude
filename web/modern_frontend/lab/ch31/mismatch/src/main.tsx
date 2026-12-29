import { hydrateRoot } from "react-dom/client";
import { Card } from "./cases.tsx";

declare global { var __errors: string[]; var __server: Set<Element>; }
globalThis.__errors = [];
const root = document.getElementById("root")!;
globalThis.__server = new Set(root.querySelectorAll("*")); // 記住哪些元素是伺服器給的

hydrateRoot(root, <Card name={new URL(location.href).searchParams.get("case") ?? ""} />, {
  onRecoverableError: (e) => __errors.push(e instanceof Error ? e.message : String(e)),
});
