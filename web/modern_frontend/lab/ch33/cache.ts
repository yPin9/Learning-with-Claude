// 快取的鍵少了一個東西，甲的資料就給了乙。
import { AsyncLocalStorage } from "node:async_hooks";

const session = new AsyncLocalStorage<string>();
const bookings = [{ owner: "yijun", title: "供應商來訪" }, { owner: "azhe", title: "一對一" }];
const cache = (key: (args: unknown[]) => string, store = new Map<string, unknown>()) =>
  <A extends unknown[], R>(fn: (...args: A) => R) => (...args: A): R => {
    const k = key(args);
    if (!store.has(k)) store.set(k, fn(...args));
    return store.get(k) as R; // 同一個鍵一定是這個函式存進去的
  };
const byJson = cache((a) => JSON.stringify(a)), byJson2 = cache((a) => JSON.stringify(a)), byJson3 = cache((a) => JSON.stringify(a));
const titles = (owner: string) => bookings.filter((b) => b.owner === owner).map((b) => b.title).join("、");
const as = <T,>(who: string, fn: () => T) => session.run(who, fn);

const hidden = byJson(() => titles(session.getStore()!)); // 登入者沒有出現在參數裡
const explicit = byJson2((owner: string) => titles(owner));
const lossy = byJson3((q: Map<string, string>) => titles(q.get("owner")!)); // 有傳，但鍵算不出差別
const both = (name: string, f: (who: string) => string) => {
  const [a, b] = ["yijun", "azhe"].map((who) => as(who, () => f(who)));
  console.log(`${name}｜怡君看到「${a}」｜阿哲看到「${b}」｜${a === b ? "外洩" : "正確"}`);
  return a === b;
};
const r = [both("函式裡自己讀登入者", () => hidden()), both("登入者當參數", (w) => explicit(w)), both("放在 Map 裡當參數", (w) => lossy(new Map([["owner", w]])))];
console.log(`兩個不同的 Map 算出來的鍵：${JSON.stringify([new Map([["owner", "yijun"]])])} 與 ${JSON.stringify([new Map([["owner", "azhe"]])])}`);
if (String(r) !== "true,false,true") throw new Error("結果和正文寫的不同");
