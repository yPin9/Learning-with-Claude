import { Board } from "./Board.tsx";
import { BoardProvider } from "./BoardContext.tsx";
import { BookingForm } from "./BookingForm.tsx";
import { Connection } from "./Connection.tsx";
import { ErrorBoundary } from "./ErrorBoundary.tsx";
import { Header } from "./Header.tsx";

export function App() {
  return (
    <BoardProvider>
      <Header />
      <Connection />
      <main>
        <ErrorBoundary name="排程板"><Board /></ErrorBoundary>
        <aside>
          <ErrorBoundary name="訂房表單"><BookingForm /></ErrorBoundary>
        </aside>
      </main>
    </BoardProvider>
  );
}
