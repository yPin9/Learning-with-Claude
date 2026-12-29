// 每個例子都包成同一種卡片，差別只在 #out 的內容怎麼算出來。
import { Suspense, use, useId, useSyncExternalStore, type ReactNode } from "react";
import { browser } from "react-dom";

const show = (o: Intl.DateTimeFormatOptions) =>
  new Date("2026-12-02").toLocaleDateString("zh-TW", { month: "long", day: "numeric", ...o });

const Zone = () => <b id="out">{show({})}</b>;
const ZoneFixed = () => <b id="out">{show({ timeZone: "UTC" })}</b>;
const Quiet = () => <b id="out" suppressHydrationWarning>{show({})}</b>;

const RandomId = () => <b id="out" data-x={`f-${Math.random().toString(36).slice(2, 6)}`}>欄位</b>;
const StableId = () => <b id="out" data-x={useId()}>欄位</b>;

const narrow = () => innerWidth < 600;
const WidthClass = () => <b id="out" className={typeof window !== "undefined" && narrow() ? "narrow" : "wide"}>清單</b>;
function WidthStore() {
  const isNarrow = useSyncExternalStore(
    (changed) => { addEventListener("resize", changed); return () => removeEventListener("resize", changed); },
    narrow,
    () => false, // 伺服器快照：伺服器沒有寬度，水合時也先用這個值
  );
  return <b id="out" className={isNarrow ? "narrow" : "wide"}>清單</b>;
}

const Draft = () => <b id="out">{typeof window === "undefined" ? "沒有草稿" : localStorage.getItem("draft")}</b>;
function DraftBrowser() {
  use(browser("草稿存在 localStorage"));
  return <b id="out">{localStorage.getItem("draft")}</b>;
}

const Nested = () => <p><b id="out">空檔</b><div>10:00–11:00</div></p>;

export const CASES: Record<string, { title: string; el: ReactNode }> = {
  zone: { title: "沒指定時區", el: <Zone /> },
  zoneBox: { title: "　同上，外面包 Suspense", el: <Suspense><Zone /></Suspense> },
  zoneFixed: { title: "　修：timeZone", el: <ZoneFixed /> },
  quiet: { title: "　只關掉警告", el: <Quiet /> },
  randomId: { title: "亂數屬性", el: <RandomId /> },
  stableId: { title: "　修：useId", el: <StableId /> },
  widthClass: { title: "依寬度給 class", el: <WidthClass /> },
  widthStore: { title: "　修：伺服器快照", el: <WidthStore /> },
  draft: { title: "typeof window", el: <Draft /> },
  draftBrowser: { title: "　修：use(browser())", el: <Suspense fallback={<b id="out">草稿讀取中</b>}><DraftBrowser /></Suspense> },
  nested: { title: "<p> 裡放 <div>", el: <Nested /> },
};

export const Card = ({ name }: { name: string }) => (
  <section><h2>別的內容</h2><ul><li>甲</li><li>乙</li></ul>{CASES[name]?.el}</section>
);
