// 改寫自 @vitejs/plugin-rsc 官方 starter（MIT），只留本課需要的部分。使用者的程式在 ../app/root.tsx，匯出 <Root url>。
import { createTemporaryReferenceSet, decodeAction, decodeReply, loadServerAction, renderToReadableStream } from "@vitejs/plugin-rsc/rsc/server";
import type { ReactNode } from "react";
import { Root } from "../app/root.tsx";

export type Payload = { root: ReactNode; result?: { ok: boolean; data: unknown } };

export default async function handler(request: Request): Promise<Response> {
  const url = new URL(request.url);
  const flight = url.pathname.endsWith("_.rsc");
  if (flight) url.pathname = url.pathname.slice(0, -"_.rsc".length);
  let result: Payload["result"], status = 200;
  let temporaryReferences: ReturnType<typeof createTemporaryReferenceSet> | undefined;
  if (request.method === "POST") {
    const id = request.headers.get("x-rsc-action");
    if (id) {
      temporaryReferences = createTemporaryReferenceSet();
      const body = request.headers.get("content-type")?.startsWith("multipart/form-data") ? await request.formData() : await request.text();
      try {
        const args = await decodeReply(body, { temporaryReferences });
        const action = await loadServerAction(id);
        result = { ok: true, data: await action.apply(null, args) };
      } catch (e) { result = { ok: false, data: e }; status = 500; }
    } else {
      // 水合之前（或沒有 JavaScript）送出的表單
      const action = await decodeAction(await request.formData());
      await action?.();
    }
  }
  const payload: Payload = { root: <Root url={url} />, ...(result ? { result } : {}) };
  const stream = renderToReadableStream(payload, { temporaryReferences, onError: (e: unknown) => console.error("[server]", e instanceof Error ? e.message : e) });
  if (flight) return new Response(stream, { status, headers: { "content-type": "text/x-component;charset=utf-8" } });
  const ssr = await import.meta.viteRsc.loadModule<typeof import("./entry.ssr.tsx")>("ssr", "index");
  return new Response(await ssr.renderHTML(stream), { status, headers: { "content-type": "text/html;charset=utf-8" } });
}
