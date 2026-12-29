import { Suspense, type ReactNode } from "react";
import { save } from "./actions.ts";
import { ReadTheme, Show, Theme } from "./Show.tsx";

class Room { name: string; constructor(name: string) { this.name = name; } label() { return `會議室 ${this.name}`; } }

const CASES: Record<string, () => ReactNode> = {
  字串: () => <Show value="Tokyo" />,
  undefined: () => <Show value={undefined} />,
  bigint: () => <Show value={12n} />,
  Date: () => <Show value={new Date("2026-12-02")} />,
  Map: () => <Show value={new Map([["tokyo", 12]])} />,
  Promise: () => <Show value={Promise.resolve([1, 2, 3])} />,
  JSX: () => <Show value={<b>粗體</b>} />,
  "Server Function": () => <Show value={save} />,
  一般函式: () => <Show value={() => "hi"} />,
  "類別的實例": () => <Show value={new Room("Tokyo")} />,
  "沒註冊的 Symbol": () => <Show value={Symbol("room")} />,
  "直接用 Context（19.3）": () => <Theme value="深色"><ReadTheme /></Theme>,
};
export const names = Object.keys(CASES);

export function Root({ url }: { url: URL }) {
  return <html lang="zh-Hant-TW"><head><title>props</title></head><body><Suspense fallback={<p>等待</p>}>{CASES[url.searchParams.get("case") ?? ""]?.() ?? <ul id="names">{names.map((n) => <li key={n}>{n}</li>)}</ul>}</Suspense></body></html>;
}
