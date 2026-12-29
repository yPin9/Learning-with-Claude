import { Suspense, use, useState } from "react";
import { formatDate, safeJson, type Board, type Usage } from "./data.ts";

export type LoadUsage = () => Usage | Promise<Usage>;

export function Page({ board, loadUsage }: { board: Board; loadUsage: LoadUsage }) {
  return (
    <main>
      <h1>會議室看板</h1>
      <p id="date">{formatDate(board.date)}</p>
      <Rooms board={board} />
      <Suspense fallback={<p id="wait">本週使用率計算中…</p>}>
        <UsageList load={loadUsage} />
      </Suspense>
    </main>
  );
}

function Rooms({ board }: { board: Board }) {
  const [query, setQuery] = useState("");
  const rooms = board.rooms.filter((r) => r.name.toLowerCase().includes(query.trim().toLowerCase()));
  return (
    <section>
      <label>找會議室 <input id="query" value={query} onChange={(e) => setQuery(e.target.value)} /></label>
      <ul id="rooms">
        {rooms.map((r) => (
          <li key={r.id}>
            {r.name}：{board.bookings.filter((b) => b.room === r.id).map((b) => `${b.start}–${b.end} ${b.title}`).join("、") || "整天空著"}
          </li>
        ))}
      </ul>
    </section>
  );
}

function UsageList({ load }: { load: LoadUsage }) {
  const v = load();
  const usage = v instanceof Promise ? use(v) : v;
  return (
    <section>
      <h2>本週使用率</h2>
      <ul id="usage">{usage.map((u) => <li key={u.room}>{u.room} {u.percent}%</li>)}</ul>
      <Data id="usage-data" value={usage} />
    </section>
  );
}

/** 把資料放在 HTML 裡，瀏覽器那邊水合時要用同一份。type 不是 JavaScript，瀏覽器不會執行它。 */
export function Data({ id, value }: { id: string; value: unknown }) {
  return <script id={id} type="application/json" dangerouslySetInnerHTML={{ __html: safeJson(value) }} />;
}
