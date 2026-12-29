// 每塊一個邊界，但不會自己重設（answers/fixed 也是這種寫法）。
import { Board } from "./Board.tsx";
import { BoardProvider } from "./BoardContext.tsx";
import { BookingForm } from "./BookingForm.tsx";
import { ErrorBoundary } from "./ErrorBoundary.tsx";
import { Header } from "./Header.tsx";
import { MyList } from "./MyList.tsx";

export function App() {
  return (
    <BoardProvider>
      <ErrorBoundary name="日期與搜尋"><Header /></ErrorBoundary>
      <main>
        <ErrorBoundary name="會議室時段"><Board /></ErrorBoundary>
        <aside>
          <ErrorBoundary name="訂會議室的表單"><BookingForm /></ErrorBoundary>
          <ErrorBoundary name="你的預約清單"><MyList /></ErrorBoundary>
        </aside>
      </main>
    </BoardProvider>
  );
}
