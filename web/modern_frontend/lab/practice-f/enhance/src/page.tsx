// 只在伺服器執行的樣板。沒有 state、沒有事件處理，React 在這裡的工作是跳脫文字與拆元件。
import { renderToStaticMarkup } from "react-dom/server";
import { formatDate } from "../../../ch31/src/data.ts";
import { countText, fits, type Listing } from "../../hydrate/public.ts";

export type PageData = Listing & { people: number | null; css: string[]; js: string };

export const html = (data: PageData): string => "<!doctype html>" + renderToStaticMarkup(
  <html lang="zh-Hant-TW">
    <head>
      <meta charSet="utf-8" />
      <meta name="viewport" content="width=device-width, initial-scale=1" />
      <title>會議室介紹｜北辰設計</title>
      {data.css.map((href) => <link key={href} rel="stylesheet" href={href} />)}
      <script type="module" src={data.js} />
    </head>
    <body>
      <main>
        <h1>北辰設計的會議室</h1>
        <p>使用情形：{formatDate(data.today)}</p>
        <form method="get" action="/rooms">
          <label htmlFor="people">幾個人要用</label>
          <input id="people" name="people" inputMode="numeric" autoComplete="off" defaultValue={data.people ?? ""} />
          <button>篩選</button>
        </form>
        <output>{countText(data.rooms.filter((r) => fits(r.capacity, data.people)).length)}</output>
        {data.rooms.map((r) => (
          <section key={r.id} data-room={r.id} data-capacity={r.capacity} hidden={!fits(r.capacity, data.people)}>
            <h2>{r.name}</h2>
            <p>可坐 {r.capacity} 人。設備：{r.equipment.join("、") || "無"}</p>
            <p>怎麼到：{r.directions}{r.mapUrl && <> <a href={r.mapUrl}>{r.name} 的地圖</a></>}</p>
            <p>今天有人使用：{r.busy.join("、") || "整天空著"}</p>
            {r.note && <p className="note">{r.note}</p>}
          </section>
        ))}
      </main>
    </body>
  </html>,
);
