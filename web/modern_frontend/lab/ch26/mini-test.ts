// 迷你快取的行為，直接在 Node 裡測，不需要瀏覽器，也不需要 React。
import { check, finish } from "../tools/check.ts";
import { createCache } from "./mini/cache.ts";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const none = () => {};
{
  const cache = createCache({ keep: 60 });
  let sent = 0;
  const get = async () => { sent++; await sleep(20); return `第 ${sent} 版`; };
  const off = [1, 2, 3].map(() => cache.watch(["day", "12/2"], get, 1000, none));
  await sleep(40);
  console.log(`三個人要同一份：送出 ${sent} 個請求`);
  check("三個人要同一份，只抓一次", sent === 1);
  cache.watch(["day", "12/2"], get, 1000, none)();
  check("還新鮮，再來一個人也不抓", sent === 1);
  cache.watch(["day", "12/2"], get, 0, none)();
  await sleep(40);
  check("staleTime 是 0，每來一個人就重抓", sent === 2, `共 ${sent} 次`);
  const seen: string[] = [];
  const stop = cache.watch(["day", "12/2"], get, 1000, () => seen.push(cache.read(["day", "12/2"]).status));
  await cache.invalidate(["day"]);
  check("失效後馬上重抓，過程中舊資料還在", seen.join() === "refreshing,ready", seen.join(" → "));
  stop();
  off.forEach((f) => f());
  check("沒人看也先留著", cache.size() === 1);
  await sleep(90);
  check("留夠久才丟掉", cache.size() === 0);
}
{
  // 重抓送出之後才失效：先前那個回應是失效之前的樣子，不能採用。
  const cache = createCache(), replies: ((v: string) => void)[] = [];
  const get = () => new Promise<string>((ok) => replies.push(ok));
  cache.watch(["x"], get, 0, none);
  const again = cache.invalidate(["x"]);
  replies[1]!("新"); replies[0]!("舊"); // watch 與 invalidate 各送了一個
  await again; await sleep(0);
  const now = cache.read<string>(["x"]);
  check("失效之前送出的讀取作廢", now.status === "ready" && now.data === "新");
}
{
  const cache = createCache();
  let bad = false;
  const get = async () => { if (bad) throw new Error("HTTP 500"); return "資料"; };
  cache.watch(["y"], get, 0, none); await sleep(0);
  bad = true; await cache.invalidate(["y"]);
  const kept = cache.read<string>(["y"]);
  check("重抓失敗，舊資料留著", kept.status === "ready" && kept.data === "資料");
  cache.watch(["z"], get, 0, none); await sleep(0);
  check("第一次就失敗，才是 failed", cache.read(["z"]).status === "failed");
}
finish();
