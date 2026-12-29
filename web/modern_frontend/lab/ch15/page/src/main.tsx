import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Batch } from "./Batch.tsx";
import { Bail } from "./Bail.tsx";
import { Impure, Lifecycle } from "./Strict.tsx";
import { Scroll } from "./Scroll.tsx";
import { Order, Tip } from "./Timing.tsx";

const query = new URLSearchParams(location.search);
const pages: Record<string, () => React.ReactNode> = {
  "/batch": () => <Batch />,
  "/bail": () => <Bail />,
  "/lifecycle": () => <Lifecycle />,
  "/impure": () => <Impure />,
  "/scroll": () => <Scroll />,
  "/order": () => <Order busy={Number(query.get("busy"))} />,
  "/tip": () => <Tip layout={query.has("layout")} />,
};
const page = pages[location.pathname] ?? pages["/batch"]!; // /batch 一定在表裡
createRoot(document.getElementById("root")!).render(query.has("strict") ? <StrictMode>{page()}</StrictMode> : page());
