// 用 Navigation API 寫的路由。所有的換頁（連結、上一頁、程式呼叫）都經過同一個 navigate 事件。
import { load, type Screen } from "./load.ts";

export const unsaved = { dirty: false };
let render: (screen: Screen) => void;

async function show(url: URL, signal: AbortSignal) {
  const screen = await load(url, signal);
  signal.throwIfAborted();
  render(screen);
}
export const refresh = () => show(new URL(location.href), new AbortController().signal);

export function start(draw: (screen: Screen) => void) {
  render = draw;
  navigation.addEventListener("navigate", (e) => {
    if (!e.canIntercept || e.hashChange || e.downloadRequest !== null || e.formData) return; // 照瀏覽器原本的做法
    if (unsaved.dirty && e.cancelable && !confirm("還有沒送出的內容，要離開嗎？")) return e.preventDefault();
    const url = new URL(e.destination.url), stay = url.pathname === location.pathname;
    unsaved.dirty = false;
    e.intercept({
      handler: () => show(url, e.signal), // 又換頁時，e.signal 會自動取消
      focusReset: "manual", // 焦點由 Page 元件帶到大標題
      scroll: stay ? "manual" : "after-transition", // 前進捲到頂端，上一頁還原位置
    });
  });
  addEventListener("beforeunload", (e) => { if (unsaved.dirty) e.preventDefault(); });
  void refresh();
}
