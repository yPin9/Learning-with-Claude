// 伺服器的進入點。回傳元素，由 ssr.ts 決定要用哪一支 API 變成 HTML。
import { createElement } from "react";
import type { Board } from "./data.ts";
import { Document } from "./Document.tsx";
import type { LoadUsage } from "./Page.tsx";

export const page = (board: Board, loadUsage: LoadUsage) => createElement(Document, { board, loadUsage });
