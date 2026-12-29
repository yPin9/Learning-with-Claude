import { lazy, Suspense, useState } from "react";
import { createRoot } from "react-dom/client";
import { MyList } from "./MyList.tsx";

const Help = lazy(() => import("./Help.tsx")), Alerts = lazy(() => import("./Alerts.tsx"));

function Page() {
  const [open, setOpen] = useState<string[]>([]);
  return (
    <>
      <MyList />
      {["Help", "Alerts"].map((name) => <button key={name} type="button" onClick={() => setOpen([...open, name])}>打開 {name}</button>)}
      <Suspense>{open.includes("Help") && <Help />}</Suspense>
      <Suspense>{open.includes("Alerts") && <Alerts />}</Suspense>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<Page />); // index.html 裡一定有 #root
