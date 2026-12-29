// 用 History API 寫的路由：網址 → 資料 → 畫面。
import { load, type Screen } from "./load.ts";

export const unsaved = { dirty: false };
let render: (screen: Screen) => void;
let running: AbortController | undefined;

/** 把畫面換成目前網址的那一頁。新的一次會取消上一次，慢的回應不會蓋掉新的。 */
export async function refresh(): Promise<boolean> {
  running?.abort();
  const mine = (running = new AbortController());
  try {
    const screen = await load(new URL(location.href), mine.signal);
    if (mine.signal.aborted) return false;
    render(screen);
    return true;
  } catch (e) {
    if (mine.signal.aborted) return false;
    throw e;
  }
}

function mayLeave(): boolean {
  if (unsaved.dirty && !confirm("還有沒送出的內容，要離開嗎？")) return false;
  unsaved.dirty = false;
  return true;
}

/** 這次點擊該不該由我們接手？修飾鍵、下載、別的網站，都交還給瀏覽器。 */
function ours(e: MouseEvent): HTMLAnchorElement | null {
  const a = e.target instanceof Element ? e.target.closest("a") : null;
  if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return null;
  return a.origin === location.origin && !a.target && !a.hasAttribute("download") ? a : null;
}

export function start(show: (screen: Screen) => void) {
  render = show;
  addEventListener("click", async (e) => {
    const a = ours(e);
    if (!a) return;
    e.preventDefault();
    if (!mayLeave()) return;
    history.pushState(null, "", a.href);
    if ((await refresh()) && a.dataset.stay === undefined) scrollTo(0, 0);
  });
  addEventListener("popstate", () => { unsaved.dirty = false; void refresh(); }); // 網址已經換好了，來不及攔
  addEventListener("beforeunload", (e) => { if (unsaved.dirty) e.preventDefault(); }); // 關分頁、重新整理
  void refresh();
}
