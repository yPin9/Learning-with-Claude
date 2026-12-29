import path from "node:path";
import type { ReactNode } from "react";
import { bundle, loadModule } from "../kit.ts"; // 它會先把 React 固定成正式版，所以要排在 react-dom 前面
import { renderToString } from "react-dom/server";
import type { Open } from "../contract.ts";
import type { PageData } from "./src/Page.tsx";

export const open: Open = async ({ load, mode }) => {
  const client = await bundle(path.join(import.meta.dirname, "src/main.tsx"), mode); // { publicDir, js, css }
  const { page } = await loadModule<{ page: (data: PageData) => ReactNode }>(path.join(import.meta.dirname, "src/server.tsx"));

  return {
    publicDir: client.publicDir,
    async handler(req, res) {
      const url = new URL(req.url ?? "/", "http://localhost");
      if (url.pathname !== "/rooms") return false;
      const { now } = await load(); // 還有 rooms 與 bookings，看 ../contract.ts
      res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
      res.end(renderToString(page({ today: now.slice(0, 10) })));
      return true;
    },
  };
};
