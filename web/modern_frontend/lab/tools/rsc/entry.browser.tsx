// 為了好懂，水合時另外抓一次 Flight（網址加 _.rsc）。正式框架會把它內嵌在 HTML，省掉這一趟。
import { createFromFetch, createTemporaryReferenceSet, encodeReply, setServerCallback } from "@vitejs/plugin-rsc/browser";
import { startTransition, useState } from "react";
import { hydrateRoot } from "react-dom/client";
import type { Payload } from "./entry.rsc.tsx";

const flightUrl = () => { const u = new URL(location.href); u.pathname += "_.rsc"; return u; };
let update: (p: Payload) => void = () => {};

function Shell({ initial }: { initial: Payload }) {
  const [payload, setPayload] = useState(initial);
  update = (p) => startTransition(() => setPayload(p));
  return payload.root;
}

setServerCallback(async (id, args) => {
  const temporaryReferences = createTemporaryReferenceSet();
  const body = await encodeReply(args, { temporaryReferences });
  const payload = await createFromFetch<Payload>(fetch(flightUrl(), { method: "POST", headers: { "x-rsc-action": id }, body }), { temporaryReferences });
  update(payload);
  if (!payload.result?.ok) throw payload.result?.data;
  return payload.result.data;
});

const initial = await createFromFetch<Payload>(fetch(flightUrl()));
hydrateRoot(document, <Shell initial={initial} />);
document.documentElement.dataset.hydrated = "yes"; // 給測試腳本等待用；水合本身可能稍晚才完成
