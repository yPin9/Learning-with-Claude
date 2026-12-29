import { createRoot } from "react-dom/client";
import { Contract } from "./Contract.tsx";
import { Dates } from "./Dates.tsx";
import { Search } from "./Search.tsx";
import { Two } from "./Two.tsx";
import { Views } from "./Views.tsx";

const page = { "/contract": Contract, "/dates": Dates, "/search": Search, "/two": Two, "/views": Views }[location.pathname] ?? Contract;
const Page = page;
createRoot(document.getElementById("root")!).render(<Page />); // index.html 裡一定有 #root
