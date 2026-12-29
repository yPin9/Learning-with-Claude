import { createFromReadableStream, getClientEntryUrl } from "@vitejs/plugin-rsc/ssr";
import { use } from "react";
import { renderToReadableStream } from "react-dom/server.edge";
import type { Payload } from "./entry.rsc.tsx";

export async function renderHTML(flight: ReadableStream<Uint8Array>): Promise<ReadableStream<Uint8Array>> {
  let payload: Promise<Payload> | undefined;
  function SsrRoot() {
    payload ??= createFromReadableStream<Payload>(flight);
    return use(payload).root;
  }
  return renderToReadableStream(<SsrRoot />, { bootstrapModules: [getClientEntryUrl()] });
}
