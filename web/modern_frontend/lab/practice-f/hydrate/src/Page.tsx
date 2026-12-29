import { useEffect, useRef, useState } from "react";
import { formatDate, safeJson } from "../../../ch31/src/data.ts";
import { countText, fits, parsePeople, remember, type Listing, type PublicRoom } from "../public.ts";

export type PageData = Listing & { people: number | null; css: string[] };

/** 整份文件都由 React 產生，伺服器與瀏覽器渲染同一個元件。 */
export function Document({ data }: { data: PageData }) {
  return (
    <html lang="zh-Hant-TW">
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>會議室介紹｜北辰設計</title>
        {data.css.map((href) => <link key={href} rel="stylesheet" href={href} />)}
      </head>
      <body>
        <main>
          <h1>北辰設計的會議室</h1>
          <p>使用情形：{formatDate(data.today)}</p>
          <Finder rooms={data.rooms} people={data.people} />
        </main>
        <script id="page-data" type="application/json" dangerouslySetInnerHTML={{ __html: safeJson(data) }} />
      </body>
    </html>
  );
}

function Finder({ rooms, people }: { rooms: PublicRoom[]; people: number | null }) {
  const [want, setWant] = useState(people);
  const box = useRef<HTMLInputElement>(null);
  const shown = rooms.filter((r) => fits(r.capacity, want));

  function search(text: string) {
    const next = parsePeople(text);
    setWant(next);
    remember(next);
  }
  useEffect(() => {
    const early = box.current?.value ?? ""; // 程式到達之前就打好的字，只有 DOM 知道
    if (parsePeople(early) !== people) search(early);
  }, [people]);

  return (
    <>
      <form method="get" action="/rooms">
        <label htmlFor="people">幾個人要用</label>
        <input ref={box} id="people" name="people" inputMode="numeric" autoComplete="off" defaultValue={people ?? ""} onChange={(e) => search(e.target.value)} />
        <button>篩選</button>
      </form>
      <output>{countText(shown.length)}</output>
      {shown.map((r) => <Card key={r.id} room={r} />)}
    </>
  );
}

function Card({ room }: { room: PublicRoom }) {
  return (
    <section data-room={room.id}>
      <h2>{room.name}</h2>
      <p>可坐 {room.capacity} 人。設備：{room.equipment.join("、") || "無"}</p>
      <p>怎麼到：{room.directions}{room.mapUrl && <> <a href={room.mapUrl}>{room.name} 的地圖</a></>}</p>
      <p>今天有人使用：{room.busy.join("、") || "整天空著"}</p>
      {room.note && <p className="note">{room.note}</p>}
    </section>
  );
}
