import { ViewTransition } from "react";
import { Board } from "./Board.tsx";
import { BoardProvider } from "./BoardContext.tsx";
import { BookingForm } from "./BookingForm.tsx";
import { Header } from "./Header.tsx";
import { MyList } from "./MyList.tsx";
import "./motion.css";

// 只有標了方向的更新才滑動；別人改了一筆預約、打字搜尋，都不該讓整塊板子動起來。
const SLIDE = { later: "slide-later", earlier: "slide-earlier", default: "none" };

export function App() {
  return (
    <BoardProvider>
      <Header />
      <main>
        <ViewTransition default="none" update={SLIDE}>
          <Board />
        </ViewTransition>
        <aside>
          <BookingForm />
          <MyList />
        </aside>
      </main>
    </BoardProvider>
  );
}
