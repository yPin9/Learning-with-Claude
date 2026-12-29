// 對照組：同一個 <Page>，資料由瀏覽器自己抓。
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Board, Usage } from "./data.ts";
import { Page } from "./Page.tsx";

const usage = fetch("/api/usage").then((r) => r.json() as Promise<Usage>);

function App() {
  const [board, setBoard] = useState<Board | null>(null);
  useEffect(() => {
    void fetch("/api/board").then((r) => r.json() as Promise<Board>).then(setBoard);
    document.documentElement.dataset.ready = "yes";
  }, []);
  return board ? <Page board={board} loadUsage={() => usage} /> : <p>讀取中…</p>;
}

createRoot(document.getElementById("root")!).render(<App />);
