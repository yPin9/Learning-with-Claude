import { createRoot } from "react-dom/client";
import { FromState, FromStore } from "./Jump.tsx";
import { FetchRooms, Loaders } from "./Waterfall.tsx";

const PAGES: Record<string, () => React.ReactNode> = { "/component": FetchRooms, "/loader": Loaders, "/store": FromStore, "/state": FromState };
const Page = PAGES[location.pathname];
if (!Page) throw new Error(`沒有這一頁：${location.pathname}`);
createRoot(document.getElementById("root")!).render(<Page />); // index.html 裡一定有 #root
