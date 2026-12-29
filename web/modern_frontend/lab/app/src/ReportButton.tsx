import { useState } from "react";
import { useBoard } from "./BoardContext.tsx";
import { buildReport } from "./report.ts";

export function ReportButton() {
  const { bookings, rooms } = useBoard();
  const [text, setText] = useState("");
  return (
    <div className="report">
      <button id="report" type="button" onClick={() => setText(buildReport(rooms, bookings))}>使用率報表</button>
      {text && <pre id="report-text">{text}</pre>}
    </div>
  );
}
