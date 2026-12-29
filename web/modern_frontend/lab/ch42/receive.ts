// 收到報告之後的事：把 source map 收走、還原位置、算出分組用的指紋。
import fs from "node:fs";
import { SourceMap } from "node:module";
import path from "node:path";
import type { Batch, Event, Frame } from "./app/src/monitor.ts";

export type Maps = Map<string, SourceMap>;
export type Place = { file: string; line: number; text: string; own: boolean };

/** 把 .map 從要部署的目錄移走。真實專案是上傳到監測系統，這裡留在記憶體。鍵是程式檔的網址路徑，含內容雜湊，所以不同版本不會打架。 */
export function takeMaps(dir: string): Maps {
  const maps: Maps = new Map();
  for (const f of fs.readdirSync(dir, { recursive: true, encoding: "utf8" }).filter((f) => f.endsWith(".js.map"))) {
    maps.set(`/${f.slice(0, -4).replaceAll(path.sep, "/")}`, new SourceMap(JSON.parse(fs.readFileSync(path.join(dir, f), "utf8"))));
    fs.rmSync(path.join(dir, f));
  }
  if (!maps.size) throw new Error("沒有找到 source map，build.sourcemap 大概沒開");
  return maps;
}

export function locate(frames: Frame[], maps: Maps): Place[] {
  return frames.flatMap((f): Place[] => {
    const map = maps.get(f.file), at = map?.findEntry(f.line - 1, f.col - 1); // 堆疊從 1 數，source map 從 0 數
    if (!map || !at || !("originalSource" in at)) return [];
    const i = map.payload.sources.indexOf(at.originalSource);
    return [{
      file: at.originalSource.replace(/^(\.\.\/)+|.*(?=node_modules\/)/g, ""), line: at.originalLine + 1,
      text: map.payload.sourcesContent[i]?.split("\n")[at.originalLine]?.trim() ?? "", own: !at.originalSource.includes("node_modules"),
    }];
  });
}

/** 同一個錯，換了版本也要得到同一個字串：用自己程式的前三格，記「檔案＋那一行的內容」，不記行號。 */
export function fingerprint(e: Event, places: Place[]): string {
  const own = places.filter((p) => p.own).slice(0, 3).map((p) => `${p.file} ${p.text}`);
  return [e.name, ...(own.length ? own : [e.message])].join(" | ");
}

/** 分成四堆。「看不出來源」不能當雜訊丟掉：自己的程式也可能落在這裡。 */
export function triage(e: Event & { version: string }, current: string): string {
  if (e.kind !== "resource" && e.frames.length === 0) return "看不出來源";
  if (e.frames.length > 0 && e.frames.every((f) => !f.file.startsWith("/"))) return "別人的程式";
  return e.version === current ? "自己的" : "自己的，舊版";
}

/** 把一批一批的回報攤平。同一個端點也會收到 CSP 報告，那是另一種格式，這裡略過。 */
export const events = (reports: unknown[]) => (reports as Partial<Batch>[]).flatMap((b) => (b.events ?? []).map((e) => ({ ...e, version: b.version ?? "", visit: b.visit ?? "", path: b.path ?? "" })));
/** 等到條件成立，最多五秒。 */
export async function until(ok: () => boolean): Promise<void> {
  for (let i = 0; i < 100 && !ok(); i++) await new Promise((r) => setTimeout(r, 50));
}
