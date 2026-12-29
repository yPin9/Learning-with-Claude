import { Board } from "./Board.tsx";
import { BoardProvider, useBoard } from "./BoardContext.tsx";
import { BookingForm } from "./BookingForm.tsx";
import { ErrorBoundary } from "./ErrorBoundary.tsx";
import { Header } from "./Header.tsx";
import { MyList } from "./MyList.tsx";

export function App() {
  return (
    <ErrorBoundary name="排程板" fallback={() => <Down />}>
      <BoardProvider><Blocks /></BoardProvider>
    </ErrorBoundary>
  );
}

function Blocks() {
  const { date, rooms, bookings, reload } = useBoard();
  const data = [date, rooms, bookings];
  return (
    <>
      <ErrorBoundary name="日期與搜尋" resetKeys={data}><Header /></ErrorBoundary>
      <main>
        <ErrorBoundary name="會議室時段" resetKeys={data} onRetry={reload}><Board /></ErrorBoundary>
        <aside>
          <ErrorBoundary name="訂會議室的表單" resetKeys={data}><BookingForm /></ErrorBoundary>
          <ErrorBoundary name="你的預約清單" resetKeys={data} onRetry={reload}><MyList /></ErrorBoundary>
        </aside>
      </main>
    </>
  );
}

/** 連提供資料的那一層都壞了，頁面上沒有東西可以救，只能請使用者重新載入。 */
function Down() {
  return (
    <div role="alert" className="failed">
      <h1>排程板打不開</h1>
      <p>已經訂好的預約不受影響。</p>
      <button type="button" onClick={() => location.reload()}>重新載入</button>
    </div>
  );
}
