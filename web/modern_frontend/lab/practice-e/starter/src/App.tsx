import { Component, type ErrorInfo, type ReactNode } from "react";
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

export function App() {
  return (
    <BoardProvider>
      <Header />
      <Connection />
      <main>
        <ErrorBoundary name="排程板"><Board /></ErrorBoundary>
        <aside>
          <ErrorBoundary name="訂房表單"><BookingForm /></ErrorBoundary>
          <ErrorBoundary name="我的預約"><MyList /></ErrorBoundary>
        </aside>
      </main>
    </BoardProvider>
  );
}
