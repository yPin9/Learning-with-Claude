import { useState } from "react";
import type { Booking, Room } from "../../shared/domain.ts";
import { useBoard } from "./BoardContext.tsx";
import { formatDate } from "./format.ts";

type Build = (rooms: Room[], bookings: Booking[]) => string;
type Report = { status: "closed" } | { status: "loading" } | { status: "failed" } | { status: "open"; build: Build };

const load = (): Promise<Build> => import("./report.ts").then((m) => m.buildReport);
/** 快要用到時先下載。這裡失敗不必說，真的按下去時會再試一次，那時才告訴使用者。 */
const warm = () => { load().catch(() => {}); };

/** 報表遇到壞資料會丟例外，要換成一句話，不能讓整個標題列跟著壞掉。 */
function textOf(build: Build, rooms: Room[], bookings: Booking[]): string {
  try { return build(rooms, bookings); } catch { return "這天的預約資料有問題，算不出使用率。"; }
}

export function ReportButton() {
  const { bookings, date, rooms, loading, failed } = useBoard();
  const [report, setReport] = useState<Report>({ status: "closed" });

  async function toggle() {
    if (report.status === "loading") return;
    if (report.status === "open") return setReport({ status: "closed" });
    setReport({ status: "loading" });
    try { setReport({ status: "open", build: await load() }); } catch { setReport({ status: "failed" }); }
  }

  return (
    <div className="report">
      <button id="report" type="button" aria-expanded={report.status === "open"} onPointerEnter={warm} onFocus={warm} onClick={toggle}>使用率報表</button>
      <output>{report.status === "loading" ? "報表載入中…" : ""}</output>
      {report.status === "failed" && (
        <p id="report-failed" role="alert">
          報表沒有載入成功，請再按一次。還是不行的話，排程板可能剛更新過：
          <button type="button" onClick={() => location.reload()}>重新載入頁面</button>（還沒送出的內容會清掉）
        </p>
      )}
      {report.status === "open" && (
        <>
          <strong id="report-date">{formatDate(date)}</strong>
          <pre id="report-text">{loading || failed ? "這一天的預約還沒讀到，現在算會是錯的。" : textOf(report.build, rooms, bookings)}</pre>
        </>
      )}
    </div>
  );
}
