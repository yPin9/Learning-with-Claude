import { Component, Suspense, type ErrorInfo, type ReactNode } from "react";
import { Board } from "./Board.tsx";
import { BoardProvider } from "./BoardContext.tsx";
import { BookingForm } from "./BookingForm.tsx";
import { Connection } from "./Connection.tsx";
import { Header } from "./Header.tsx";
import { MyList } from "./MyList.tsx";

class ErrorBoundary extends Component<{ name: string; children: ReactNode }, { failed: boolean }> {
  override state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  override componentDidCatch(e: Error, info: ErrorInfo) { console.warn(this.props.name, e.message, info.componentStack); }
  override render() {
    if (!this.state.failed) return this.props.children;
    return <div role="alert">{this.props.name}暫時無法顯示。<button type="button" onClick={() => this.setState({ failed: false })}>再試一次</button></div>;
  }
}

function Waiting() {
  return <div><section id="board" aria-busy="true" style={{ minHeight: 160 }} /><output id="board-state">讀取中…</output></div>;
}

export function App() {
  return (
    <BoardProvider>
      <Header />
      <Connection />
      <main>
        <ErrorBoundary name="排程板"><Suspense fallback={<Waiting />}><Board /></Suspense></ErrorBoundary>
        <aside>
          <ErrorBoundary name="訂房表單"><BookingForm /></ErrorBoundary>
          <ErrorBoundary name="我的預約"><Suspense fallback={<section><h2>這天由我訂的</h2><p>讀取中…</p></section>}><MyList /></Suspense></ErrorBoundary>
        </aside>
      </main>
    </BoardProvider>
  );
}
