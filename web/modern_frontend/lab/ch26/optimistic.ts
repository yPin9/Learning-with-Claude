// 先把取消的那一筆拿掉，然後遇到各種不順利。記下清單每次提交的內容，看有沒有閃過不該出現的東西。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage, type Stage } from "../tools/stage.ts";

const HOWS = [["snapshot", "改快取＋快照"], ["layer", "疊一層"], ["optimistic", "useOptimistic"], ["early", "useOptimistic，沒等重抓"]] as const;
type Plan = { slow: (id: number) => number; fail: number[]; act: (s: Stage) => Promise<void> };
const press = (s: Stage, title: string) => s.page.getByRole("button", { name: `取消${title}` }).click();
const PLANS: Record<string, Plan> = {
  "取消週會，成功": { slow: () => 200, fail: [], act: (s) => press(s, "週會") },
  "取消週會，失敗": { slow: () => 200, fail: [1], act: (s) => press(s, "週會") },
  "兩筆都取消，週會較慢而且失敗": { slow: (id) => (id === 1 ? 500 : 100), fail: [1], act: async (s) => { await press(s, "週會"); await press(s, "客戶簡報"); } },
  "取消週會，等待時別人改了別筆": { slow: () => 500, fail: [], act: async (s) => { await press(s, "週會"); await s.page.waitForTimeout(150); await s.page.evaluate(() => globalThis.__refetch()); } },
};
const got: Record<string, Record<string, string>> = {};
const built = await buildApp({ root: "ch26" });
try {
  let plan = Object.values(PLANS)[0]!; // 至少有一個情境；後端每次都看目前是哪一個
  await stage({
    built, open: null,
    server: {
      latency: (m) => (m === "GET" ? 60 : 0),
      handler: async (req, res) => {
        if (req.method !== "DELETE") return false;
        const id = Number(req.url!.split("/").at(-1)); // 只有實驗頁會來，網址一定是這個樣子
        await new Promise((r) => setTimeout(r, plan.slow(id)));
        if (!plan.fail.includes(id)) return false;
        res.writeHead(500).end("{}");
        return true;
      },
    },
  }, async (s) => {
    for (const [name, now] of Object.entries(PLANS)) {
      plan = now;
      console.log(`-- ${name}`);
      for (const [how, label] of HOWS) {
        await s.page.request.post(`${s.url}/api/reset`, { data: {} });
        await s.page.goto(`${s.url}/cancel?how=${how}`);
        await s.page.getByRole("button").first().waitFor();
        await s.page.evaluate(() => { globalThis.__log.length = 0; });
        await plan.act(s);
        await s.page.waitForTimeout(700);
        const log = await s.page.evaluate(() => globalThis.__log);
        if (!log.length) throw new Error("清單沒有變過，實驗無效");
        (got[name] ??= {})[how] = log.join(" → ");
        console.log(`${label}：${log.join(" → ")}`);
      }
    }
  });
} finally { built.cleanup(); }
const [ok, bad, two, other] = Object.keys(PLANS).map((k) => got[k]!) as [Record<string, string>, Record<string, string>, Record<string, string>, Record<string, string>]; // 上面剛好四個情境
const BOTH = "週會、客戶簡報";
check("四種寫法失敗後都會回來", HOWS.every(([h]) => bad[h]!.endsWith(BOTH)));
check("useOptimistic 沒等重抓，成功也會閃回來", ok.early!.includes(BOTH) && !ok.optimistic!.includes(BOTH));
check("快照會把別人成功的取消也放回來", two.snapshot!.includes(BOTH) && !two.layer!.includes(BOTH) && !two.optimistic!.includes(BOTH));
check("等待時重抓，寫進快取的修改會被蓋掉", other.snapshot!.includes(BOTH) && !other.layer!.includes(BOTH) && !other.optimistic!.includes(BOTH));
finish();
