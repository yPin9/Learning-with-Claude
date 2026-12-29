// 殺死開關。平常收在 repo 裡，出事時把它發布成同一個網址 /sw.js。沒有 fetch 處理，請求全部照平常走網路。
declare const self: ServiceWorkerGlobalScope;

self.addEventListener("install", () => { self.skipWaiting(); }); // 不等舊的分頁關掉
self.addEventListener("activate", (e) => e.waitUntil(leave()));

async function leave() {
  for (const name of await caches.keys()) if (name.startsWith("board-")) await caches.delete(name); // 只清自己的
  const pages = await self.clients.matchAll({ type: "window" });
  for (const page of pages) void (page as WindowClient).navigate(page.url).catch(() => null); // type: "window" 保證是 WindowClient
  await self.registration.unregister(); // 之後的造訪完全不經過 service worker
}
export {}; // 讓 TypeScript 把它當成獨立的檔案；發布時由 pwa.ts 拿掉
