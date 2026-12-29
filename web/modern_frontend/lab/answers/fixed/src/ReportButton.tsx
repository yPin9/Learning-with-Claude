import { useState } from "react";
import { useBoard } from "./BoardContext.tsx";

export function ReportButton() {
  const { bookings, rooms } = useBoard();
  const [text, setText] = useState("");
  const run = () =>
    import("./report.ts").then(({ buildReport }) => setText(buildReport(rooms, bookings))).catch(() => setText("報表載入失敗，請再按一次"));
  return (
    <div className="report">
      <button id="report" type="button" onClick={run}>使用率報表</button>
      {text && <pre id="report-text">{text}</pre>}
    </div>
  );
}
