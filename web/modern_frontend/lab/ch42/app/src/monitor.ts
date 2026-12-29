// 錯誤回報器。沒有 React，任何頁面都能用；main.tsx 要第一個匯入它，之後的模組出錯才收得到。
export type Frame = { fn: string; file: string; line: number; col: number };
export type Kind = "error" | "promise" | "resource" | "react-uncaught" | "react-caught" | "react-recoverable" | "handled";
export type Event = { kind: Kind; name: string; message: string; frames: Frame[]; tree: Frame[]; count: number };
export type Batch = { version: string; path: string; visit: string; dropped: number; events: Event[] };

const LIMIT = 20; // 一次造訪最多記幾種錯誤
const WAIT = 1000; // 湊一批再送
const visit = crypto.randomUUID(); // 只活在這一頁的記憶體裡，用來數「幾次造訪遇到」，認不出是誰
const version = document.querySelector<HTMLMetaElement>('meta[name="build"]')?.content ?? "unknown";
const known = new Map<string, Event>();
let waiting: ReturnType<typeof setTimeout> | undefined, dropped = 0;

/** 訊息裡可能夾帶使用者的資料。只留下程式的部分。 */
export function clean(text: string): string {
  return text
    .replace(/Unexpected token .*/s, "Unexpected token …") // JSON.parse 會把內容引進訊息裡
    .replace(/"[^"]*"/g, '"…"')
    .replace(/[^\s@]+@[^\s@]+\.[^\s@]+/g, "<信箱>")
    .replace(/\?[^\s)]*/g, "") // 網址的查詢字串
    .replace(/\d[\d:-]{3,}/g, "<數字>") // 編號、日期、時間；三位數以內留著，錯誤代碼會用到
    .slice(0, 200);
}

/** Chrome 寫「at 函式 (網址:行:欄)」，Firefox 和 Safari 寫「函式@網址:行:欄」。第一行的訊息不會符合，所以不會混進來。 */
export function parse(stack = ""): Frame[] {
  return stack.split("\n").flatMap((row): Frame[] => {
    const m = /^\s*at (?:(.*?) \()?(\S+?):(\d+):(\d+)\)?$/.exec(row) ?? /^(.*?)@(\S+?):(\d+):(\d+)$/.exec(row);
    if (!m) return [];
    const url = URL.parse(m[2]!), own = url?.origin === location.origin;
    return [{ fn: m[1] ?? "", file: own ? url!.pathname : url ? `${url.protocol}//${url.host}` : "?", line: Number(m[3]), col: Number(m[4]) }];
  }).slice(0, 15); // 一批最多 64 kB，所以每筆都要有上限
}

export function report(kind: Kind, cause: unknown, componentStack?: string | null): void {
  const e = cause instanceof Error ? cause : new Error(`丟出的不是 Error，是 ${typeof cause}`); // 內容不送，可能是使用者的資料
  add({ kind, name: e.name, message: clean(e.message), frames: cause instanceof Error ? parse(e.stack) : [], tree: parse(componentStack ?? ""), count: 1 });
}

function add(event: Event): void {
  const key = JSON.stringify([event.kind, event.name, event.message, event.frames[0]]), same = known.get(key);
  if (same) same.count++;
  else if (known.size < LIMIT) known.set(key, event);
  else dropped++;
  waiting ??= setTimeout(flush, WAIT);
}

export function flush(): void {
  clearTimeout(waiting); waiting = undefined;
  const events = [...known.values()].filter((e) => e.count > 0);
  if (!events.length && !dropped) return;
  const batch: Batch = { version, path: location.pathname, visit, dropped, events };
  navigator.sendBeacon("/api/telemetry", JSON.stringify(batch)); // 送不出去就算了：回報失敗不可以再產生一筆錯誤
  for (const e of events) e.count = 0; // 留著空的紀錄，同一種錯誤再發生只加次數，不佔新的名額
  dropped = 0;
}

addEventListener("error", (e: globalThis.Event) => {
  if (e instanceof ErrorEvent && e.error != null) return report("error", e.error);
  // 沒有錯誤物件（別的網域的腳本）。不要自己 new Error()，那樣堆疊會指向這個檔案，看起來像自己的錯。
  if (e instanceof ErrorEvent) return add({ kind: "error", name: "Error", message: clean(e.message), frames: [], tree: [], count: 1 });
  const el = e.target as HTMLImageElement & HTMLLinkElement; // 圖片、腳本、樣式表載入失敗
  add({ kind: "resource", name: el.tagName, message: `載入失敗 ${URL.parse(el.src || el.href)?.pathname ?? "?"}`, frames: [], tree: [], count: 1 });
}, true); // 資源的 error 不會往上冒，要在捕獲階段聽
addEventListener("unhandledrejection", (e) => report("promise", e.reason));
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") flush(); });

/** 交給 createRoot 的第二個參數。自己接手之後，React 就不再印到主控台，所以要補回來。 */
export const rootOptions = {
  onUncaughtError(e: unknown, info: { componentStack?: string | undefined }) { console.error(e); report("react-uncaught", e, info.componentStack); },
  onCaughtError(e: unknown, info: { componentStack?: string | undefined }) { console.error(e); report("react-caught", e, info.componentStack); },
  onRecoverableError(e: unknown, info: { componentStack?: string | undefined }) { console.warn(e); report("react-recoverable", e, info.componentStack); },
};
