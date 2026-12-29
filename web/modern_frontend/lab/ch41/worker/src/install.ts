// 註冊 service worker，並在新版準備好時通知畫面。
import { setLine } from "./line.ts";
import { workerUrl } from "./trusted.ts";

export async function install(): Promise<void> {
  if (!import.meta.env.PROD || !("serviceWorker" in navigator)) return; // 開發時不要裝，否則改了程式看不到
  const workers = navigator.serviceWorker, hadOne = workers.controller !== null;
  const registration = await workers.register(workerUrl());
  let pressed = false;
  const offer = (next: ServiceWorker) => setLine({ update: () => { pressed = true; next.postMessage("換你上場"); } });
  if (registration.waiting && hadOne) offer(registration.waiting); // 上次就準備好了，只是還沒換
  registration.addEventListener("updatefound", () => {
    const next = registration.installing;
    next?.addEventListener("statechange", () => { if (next.state === "installed" && hadOne) offer(next); }); // 第一次安裝不算新版
  });
  workers.addEventListener("controllerchange", () => { // 換手了。程式和 service worker 要同一版，所以要重新載入
    if (!hadOne) return;
    if (pressed) location.reload();
    else setLine({ update: () => location.reload() }); // 按更新的是另一個分頁，這裡可能有打到一半的表單，不替使用者重載
  });
  setInterval(() => registration.update().catch(() => {}), 60 * 60 * 1000); // 整天不關的分頁不會換頁，要自己去問
}
