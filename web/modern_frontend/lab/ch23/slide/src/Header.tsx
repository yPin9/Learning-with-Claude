import { addTransitionType, startTransition } from "react";
import { addDays } from "../../shared/domain.ts";
import { useBoard } from "./BoardContext.tsx";
import { formatDate } from "./format.ts";
import { ReportButton } from "./ReportButton.tsx";

export function Header() {
  const { date, setDate, query, setQuery } = useBoard();
  const go = (n: number) => startTransition(() => { addTransitionType(n > 0 ? "later" : "earlier"); setDate(addDays(date, n)); });
  return (
    <header>
      <h1>排程板</h1>
      <div className="days">
        <button type="button" onClick={() => go(-1)}>前一天</button>
        <strong id="date" data-date={date}>{formatDate(date)}</strong>
        <button type="button" onClick={() => go(1)}>後一天</button>
      </div>
      <label>
        找會議室 <input id="query" value={query} onChange={(e) => setQuery(e.target.value)} />
      </label>
      <ReportButton />
    </header>
  );
}
