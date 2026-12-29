// 唯讀排程板。沒有 "use client" 的檔案都只在伺服器執行。
import { formatDate } from "./src/format.ts";
import { buildReport } from "./src/report.ts"; // v1 的報表，連同 zod，一行都沒改
import { bookingsOn, rooms } from "./db.ts";
import { Filter } from "./ui/Filter.tsx";
import { Fold } from "./ui/Fold.tsx";
import { Nav } from "./ui/Nav.tsx";

export function Root({ url }: { url: URL }) {
  const date = url.searchParams.get("date") ?? "2026-12-02";
  return (
    <html lang="zh-Hant-TW">
      <head><meta charSet="utf-8" /><title>唯讀排程板</title></head>
      <body>
        <h1 id="date">{formatDate(date)}</h1>
        <Nav date={date} />
        <Board date={date} />
        <Fold title="使用率報表"><Report date={date} /></Fold>
      </body>
    </html>
  );
}

async function Board({ date }: { date: string }) {
  const [all, bookings] = await Promise.all([rooms(), bookingsOn(date)]);
  return (
    <Filter items={all.map((r) => ({
      name: r.name,
      row: <span>{r.name}（{r.capacity} 人）：{bookings.filter((b) => b.room === r.id).map((b) => `${b.start}–${b.end} ${b.title}`).join("、") || "整天空著"}</span>,
    }))} />
  );
}

async function Report({ date }: { date: string }) {
  return <pre id="report">{buildReport(await rooms(), await bookingsOn(date))}</pre>;
}
