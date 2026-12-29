import "../../style.css";
import { hydrateRoot } from "react-dom/client";
import { Document, type PageData } from "./Page.tsx";

// 同一台伺服器剛寫進 HTML 的資料，所以直接斷言型別
const data = JSON.parse(document.getElementById("page-data")?.textContent ?? "null") as PageData;
hydrateRoot(document, <Document data={data} />);
