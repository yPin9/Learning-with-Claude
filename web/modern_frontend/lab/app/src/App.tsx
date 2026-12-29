import { Board } from "./Board.tsx";
import { BoardProvider } from "./BoardContext.tsx";
import { BookingForm } from "./BookingForm.tsx";
import { Header } from "./Header.tsx";
import { MyList } from "./MyList.tsx";

export function App() {
  return (
    <BoardProvider>
      <Header />
      <main>
        <Board />
        <aside>
          <BookingForm />
          <MyList />
        </aside>
      </main>
    </BoardProvider>
  );
}
