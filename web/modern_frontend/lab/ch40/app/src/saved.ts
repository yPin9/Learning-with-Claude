// 存在這台裝置上的預約，以及斷線時按下、還沒送出的取消。原生 IndexedDB 是事件式的，包成 Promise 才好用。
import type { Booking } from "../../shared/domain.ts";

export type Saved = { date: string; at: number; rows: Booking[] };
const KEEP = 14; // 只留最近存的 14 天份

let opening: Promise<IDBDatabase> | undefined;
function open(): Promise<IDBDatabase> {
  return (opening ??= new Promise((ok, no) => {
    const request = indexedDB.open("board", 1);
    request.onupgradeneeded = () => { // 版本號變大時才執行；改結構都要寫在這裡
      request.result.createObjectStore("days", { keyPath: "date" });
      request.result.createObjectStore("cancels", { keyPath: "id" });
    };
    request.onsuccess = () => ok(request.result);
    request.onerror = () => no(request.error);
  }));
}
async function run<T>(store: "days" | "cancels", mode: IDBTransactionMode, act: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const tx = (await open()).transaction(store, mode), request = act(tx.objectStore(store));
  return new Promise((ok, no) => {
    tx.oncomplete = () => ok(request.result);
    tx.onabort = () => no(tx.error); // 空間不足時走這裡
  });
}

export async function remember(date: string, rows: Booking[]): Promise<void> {
  await run("days", "readwrite", (s) => s.put({ date, at: Date.now(), rows } satisfies Saved));
  const all = await run<Saved[]>("days", "readonly", (s) => s.getAll());
  for (const old of all.sort((a, b) => b.at - a.at).slice(KEEP)) await run("days", "readwrite", (s) => s.delete(old.date));
}
export const recall = (date: string) => run<Saved | undefined>("days", "readonly", (s) => s.get(date));
export const postpone = (id: number) => run("cancels", "readwrite", (s) => s.put({ id }));
export const forget = (id: number) => run("cancels", "readwrite", (s) => s.delete(id));
export const postponed = async () => (await run<{ id: number }[]>("cancels", "readonly", (s) => s.getAll())).map((c) => c.id);
