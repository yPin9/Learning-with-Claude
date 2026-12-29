// 排程板的 service worker。只管「程式」和會議室清單；預約由頁面自己管（見 app/src/saved.ts）。
declare const self: ServiceWorkerGlobalScope;
declare const VERSION: string, FILES: string[]; // 打包時由 pwa.ts 寫在檔案最前面

const SHELL = `board-shell-${VERSION}`; // 每一版一個，不和正在用的那一版混在一起
const DATA = "board-data"; // 跨版本共用

self.addEventListener("install", (e) => e.waitUntil(prepare()));
self.addEventListener("activate", (e) => e.waitUntil(clean()));
self.addEventListener("message", (e) => { if (e.data === "換你上場") self.skipWaiting(); });
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== self.location.origin) return; // 沒有 respondWith 就照平常走網路
  if (url.pathname === "/api/rooms") return e.respondWith(savedFirst(e));
  if (url.pathname.startsWith("/api/")) return;
  // 單頁應用：不管網址是什麼，換頁拿到的都是同一份 HTML
  e.respondWith(shell(e.request.mode === "navigate" ? new Request("/") : e.request));
});

async function prepare() {
  const cache = await caches.open(SHELL);
  await cache.addAll(FILES.map((f) => new Request(f, { cache: "reload" }))); // reload：不要從 HTTP 快取拿到舊的
  await refreshRooms().catch(() => {}); // 第一次造訪的頁面還不歸我管，先替它存一份；失敗不影響安裝
}
async function clean() {
  for (const name of await caches.keys()) if (name.startsWith("board-shell-") && name !== SHELL) await caches.delete(name);
}
/** 快取優先：檔案屬於這一版，內容不會變。 */
async function shell(request: Request): Promise<Response> {
  const cache = await caches.open(SHELL);
  return (await cache.match(request)) ?? fetch(request);
}
/** 先給舊的，同時在背景更新：會議室一年才變幾次。 */
async function savedFirst(e: FetchEvent): Promise<Response> {
  const fresh = refreshRooms();
  const saved = await (await caches.open(DATA)).match("/api/rooms");
  if (!saved) return fresh;
  e.waitUntil(fresh.catch(() => {})); // 回應給出去之後，別讓瀏覽器太早把我關掉
  return saved;
}
async function refreshRooms(): Promise<Response> {
  const response = await fetch("/api/rooms");
  if (response.ok) await (await caches.open(DATA)).put("/api/rooms", response.clone());
  return response;
}
export {}; // 讓 TypeScript 把它當成獨立的檔案；發布時由 pwa.ts 拿掉
