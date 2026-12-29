import type { Board } from "./data.ts";
import { Data, Page, type LoadUsage } from "./Page.tsx";

/** 整份文件都由 React 產生，伺服器與瀏覽器渲染同一個元件。 */
export function Document({ board, loadUsage }: { board: Board; loadUsage: LoadUsage }) {
  return (
    <html lang="zh-Hant-TW">
      <head>
        <meta charSet="utf-8" />
        <title>會議室看板</title>
      </head>
      <body>
        <Page board={board} loadUsage={loadUsage} />
        <Data id="board-data" value={board} />
      </body>
    </html>
  );
}
