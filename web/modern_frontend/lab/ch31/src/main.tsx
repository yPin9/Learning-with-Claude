import { useEffect } from "react";
import { hydrateRoot } from "react-dom/client";
import type { Board, Usage } from "./data.ts";
import { Document } from "./Document.tsx";

// 這兩份 JSON 是同一台伺服器剛剛寫進 HTML 的，所以直接斷言型別；外部來源要照 Ch 10 檢查。
const read = <T,>(id: string) => JSON.parse(document.getElementById(id)?.textContent ?? "null") as T;

// 使用率可能沒跟著 HTML 來（伺服器逾時或出錯），那就自己抓。Promise 要存起來，每次渲染都新建會停不下來。
let fetched: Promise<Usage> | undefined;
const loadUsage = () => document.getElementById("usage-data")
  ? read<Usage>("usage-data")
  : (fetched ??= fetch("/api/usage").then((r) => r.json() as Promise<Usage>));

function Ready() {
  useEffect(() => { document.documentElement.dataset.ready = "yes"; }, []); // 給量測腳本看
  return null;
}

hydrateRoot(document, <>
  <Document board={read<Board>("board-data")} loadUsage={loadUsage} />
  <Ready />
</>);
