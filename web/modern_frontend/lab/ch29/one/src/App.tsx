// 整頁只包一個邊界。
import { Board } from "./Board.tsx";
import { BoardProvider } from "./BoardContext.tsx";
import { BookingForm } from "./BookingForm.tsx";
import { ErrorBoundary } from "./ErrorBoundary.tsx";
import { Header } from "./Header.tsx";
import { MyList } from "./MyList.tsx";

export function App() {
  return (
    <ErrorBoundary name="排程板">
      <BoardProvider>
        <Header />
        <main><Board /><aside><BookingForm /><MyList /></aside></main>
      </BoardProvider>
    </ErrorBoundary>
  );
}
