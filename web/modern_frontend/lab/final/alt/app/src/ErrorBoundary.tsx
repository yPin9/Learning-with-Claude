import { Component, type ErrorInfo, type ReactNode } from "react";

export class ErrorBoundary extends Component<{ name: string; children: ReactNode }, { failed: boolean }> {
  override state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  override componentDidCatch(e: Error, info: ErrorInfo) { console.warn(this.props.name, e.message, info.componentStack); }
  override render() {
    if (!this.state.failed) return this.props.children;
    return <div role="alert">{this.props.name}暫時無法顯示。<button type="button" onClick={() => this.setState({ failed: false })}>再試一次</button></div>;
  }
}
