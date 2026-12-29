import { createRoot } from "react-dom/client";
import { Edit } from "./Edit.tsx";
import { ReducerForm } from "./Form.tsx";
import { Lifetime } from "./Lifetime.tsx";
import { Picked } from "./Picked.tsx";

const query = new URLSearchParams(location.search);
const pages: Record<string, () => React.ReactNode> = {
  "/picked": () => <Picked />,
  "/edit": () => <Edit how={query.get("how") ?? "initial"} />,
  "/form": () => <ReducerForm />,
};
const page = pages[location.pathname] ?? (() => <Lifetime />);
createRoot(document.getElementById("root")!).render(page()); // index.html 裡一定有 #root
