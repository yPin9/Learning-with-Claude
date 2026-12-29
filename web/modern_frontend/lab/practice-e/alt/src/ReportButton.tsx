import { useState } from "react";
import { useData } from "./BoardContext.tsx";
import { peek } from "./data.ts";

export function ReportButton() {
  const { rooms, date } = useData();
  const [text, setText] = useState("");
  const run = () => {
    const day = peek(date); // 按下去才看，不必跟著每次更新重跑
    if (day?.status !== "ready") return setText("這一天的預約還沒讀到，現在算會是錯的");
    return import("./report.ts").then(({ buildReport }) => setText(buildReport(rooms, day.rows))).catch(() => setText("報表載入失敗，請再按一次"));
  };
  return (
    <div className="report">
      <button id="report" type="button" onClick={run}>使用率報表</button>
      {text && <pre id="report-text">{text}</pre>}
    </div>
  );
}
