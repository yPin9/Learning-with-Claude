import { createRoot } from "react-dom/client";
import { formatter, type Values } from "./message.ts";
import "./page.css";

const LOADERS = { "zh-TW": () => import("./messages/zh-TW.ts"), en: () => import("./messages/en.ts"), de: () => import("./messages/de.ts"), ar: () => import("./messages/ar.ts") };
type Lang = keyof typeof LOADERS;
const isLang = (s: string): s is Lang => Object.hasOwn(LOADERS, s);
const query = new URLSearchParams(location.search), wanted = query.get("lang") ?? "zh-TW", pseudo = wanted === "pseudo";
const lang: Lang = isLang(wanted) ? wanted : "en"; // 不認得的語言退回英文

/** 假翻譯：把英文拉長四成、換成帶符號的字母。不用等翻譯，也找得到會溢出和忘了抽出來的字。 */
const stretch = (s: string) => `[${s.replace(/[aeiou]/g, (c) => "àéîöû"["aeiou".indexOf(c)]!)}${"~".repeat(Math.ceil(s.length * 0.4))}]`;

const translate = formatter(lang, (await LOADERS[lang]()).default); // 先拿到翻譯再畫，才不會先閃一次別的語言
const t = (key: string, v?: Values) => (pseudo ? stretch(translate(key, v)) : translate(key, v));
const HOURS = Array.from({ length: 12 }, (_, i) => 8 + i), BOOKED = { from: 14, to: 16 };

function Page() {
  return (
    <main className={query.get("css") === "loose" ? "loose" : "tight"}>
      <header>
        <h1>{t("title")}</h1>
        {["prev", "next", "book", "report"].map((k) => <button key={k} type="button">{t(k)}</button>)}
        <label>{t("find")} <input /></label>
      </header>
      <div className="hours">{HOURS.map((h) => <span key={h} data-hour={h}>{h}</span>)}</div>
      <div className="track"><i style={{ "--from": (BOOKED.from - 8) / 12, "--size": (BOOKED.to - BOOKED.from) / 12 } as React.CSSProperties /* React 的型別不認得自訂屬性 */}>14–16</i></div>
      <p>{t("count", { n: 21 })}</p>
    </main>
  );
}
document.documentElement.lang = lang;
document.documentElement.dir = lang === "ar" ? "rtl" : "ltr"; // 支援的語言是自己列的，方向一起列就好
createRoot(document.getElementById("root")!).render(<Page />); // index.html 裡一定有 #root
