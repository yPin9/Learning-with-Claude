// 故障腳本：扣住請求，再照指定的順序放行。先後由腳本決定，不靠計時器猜，機器忙的時候也不會誤判。
import type { ServerResponse } from "node:http";
import type { Booking } from "../shared/domain.ts";
import { start, type Running } from "../server/api.ts";
import type { Seed } from "../server/data.ts";

/** 去程：後端還沒處理。回程：後端已經處理完，只是回應還在路上。 */
type Leg = "去程" | "回程";
/** pass：照常。lost：處理了，但回應弄丟。給狀態碼：不處理，直接回這個錯。 */
type Fate = "pass" | "lost" | number;
type Rule = { match: string; leg: Leg; fate?: Fate };
/** left：瀏覽器自己不要了。match 的寫法是「GET 2026-12-03」：方法，加上網址裡的一段。 */
export type Req = { method: string; path: string; version: string | undefined; left: boolean; done: boolean; release: (fate?: Fate) => void };

export const pause = (ms: number): Promise<void> => new Promise((r) => setTimeout(r, ms));
/** 等待上限的倍數。對的版本不會等到上限，所以只影響多久才放棄錯的版本。 */
export const patience = { times: 1 };
export async function until<T>(what: string, look: () => T | Promise<T>, ms = 6000): Promise<NonNullable<T>> {
  for (const end = performance.now() + ms * patience.times; ;) {
    const v = await look();
    if (v) return v;
    if (performance.now() > end) throw new Error(`等不到：${what}`);
    await pause(15);
  }
}
const fits = (r: Req, match: string) => { const [method = "", part = ""] = match.split(" "); return r.method === method && r.path.includes(part); };

export class Backend {
  server!: Running; // open() 之後一定有
  all: Req[] = [];
  down = false; // 通知的端點回 503
  tried = 0; // 通知的端點在 503 期間被問了幾次
  dates = new Map<number, string>([[1, "2026-12-03"], [2, "2026-12-03"], [3, "2026-12-04"], [4, "2026-12-04"], [5, "2026-12-02"], [6, "2026-12-02"], [7, "2026-12-03"]]);
  #rules: Rule[] = []; #taken = new Set<Req>();

  static async open(publicDir: string, seed: Seed): Promise<Backend> {
    const b = new Backend();
    b.server = await start({ publicDir, seed, handler: async (req, res) => {
      const path = req.url ?? "", method = req.method ?? "";
      if (path === "/api/events") { if (!b.down) return false; b.tried++; res.writeHead(503).end(); return true; }
      if (!path.startsWith("/api/bookings") || req.headers["x-user"]) return false; // 帶 x-user 的是腳本自己扮演的別人
      let release: (f?: Fate) => void = () => {};
      const gate = new Promise<Fate>((ok) => { release = (f = "pass") => ok(f); });
      const r: Req = { method, path, version: req.headers["if-match"], left: false, done: false, release };
      let cut = false;
      res.on("close", () => { r.done = true; if (!res.writableFinished && !cut) r.left = true; });
      b.all.push(r);
      const rule = b.#rules.find((x) => fits(r, x.match));
      if (!rule) return false;
      if (rule.fate !== undefined) release(rule.fate);
      if (rule.leg === "回程") { hold(res, gate, () => { cut = true; }); return false; }
      const fate = await gate;
      if (fate === "lost") { hold(res, gate, () => { cut = true; }); return false; }
      if (fate === "pass") return r.left && method === "GET"; // 對方已經走了，不用回
      res.writeHead(fate, { "content-type": fate === 502 ? "text/html" : "application/json" }).end(fate === 502 ? "<h1>Bad Gateway</h1>" : '{"code":"E-5000"}');
      return true;
    } });
    return b;
  }
  /** 從現在起，符合的請求都扣住；給了 fate 就不扣，直接照那個下場處理。 */
  hold(match: string, leg: Leg = "去程", fate?: Fate): void { this.#rules.unshift({ match, leg, ...(fate !== undefined && { fate }) }); }
  /** 不再扣新的。已經扣住的要自己放。 */
  free(match: string): void { this.#rules = this.#rules.filter((r) => r.match !== match); }
  /** 下一個還沒拿過、瀏覽器還在等的請求。 */
  async take(match: string, ms?: number): Promise<Req> {
    const r = await until(`${match} 的請求`, () => this.all.find((x) => fits(x, match) && !x.left && !this.#taken.has(x)), ms);
    this.#taken.add(r);
    return r;
  }
  count(match: string): number { return this.all.filter((r) => fits(r, match)).length; }
  /** 扣住的全部放行。 */
  flush(): void { for (const r of this.all) r.release(); }
  /** 等到沒有請求在路上，而且安靜了一小段。之後看到的請求，才是接下來的操作引起的。 */
  async quiet(): Promise<void> {
    for (let n = -1; n !== this.all.length || this.all.some((r) => !r.done);) { n = this.all.length; await pause(120); }
    for (const r of this.all) this.#taken.add(r);
  }

  async #call(user: string, method: string, path: string, body?: object): Promise<Booking> {
    const res = await fetch(`${this.server.url}${path}`, { method, headers: { "x-user": user }, ...(body && { body: JSON.stringify(body) }) });
    if (!res.ok) throw new Error(`腳本自己的請求失敗：${method} ${path} → ${res.status}`);
    return (await res.json()) as Booking; // 假後端照型別回
  }
  /** 阿哲訂了一筆，半小時。 */
  async book(date: string, start: string, room = "seoul"): Promise<number> {
    const b = await this.#call("azhe", "POST", "/api/bookings", { room, title: "面試", date, start, end: start.replace(":00", ":30") });
    this.dates.set(b.id, date);
    return b.id;
  }
  /** 怡君的帳號在另一台電腦上改了一筆。 */
  change(id: number, body: object): Promise<Booking> { return this.#call("yijun", "PATCH", `/api/bookings/${id}`, body); }
  async rows(date: string): Promise<Booking[]> {
    return (await (await fetch(`${this.server.url}/api/bookings?date=${date}`, { headers: { "x-user": "script" } })).json()) as Booking[];
  }
  async close(): Promise<void> { this.flush(); await this.server.close(); }
}
/** 後端照常處理，但回應先不送出去。 */
function hold(res: ServerResponse, gate: Promise<Fate>, cutting: () => void): void {
  const { writeHead, end } = res;
  let status = 200, headers = {};
  res.writeHead = ((s: number, h: object) => { status = s; headers = h; return res; }) as typeof res.writeHead; // 假後端只用這種呼叫方式
  res.end = ((body: string) => {
    void gate.then((fate) => {
      if (fate === "lost") { cutting(); res.destroy(); return; }
      writeHead.call(res, status, headers);
      end.call(res, body, "utf8");
    });
    return res;
  }) as typeof res.end;
}
