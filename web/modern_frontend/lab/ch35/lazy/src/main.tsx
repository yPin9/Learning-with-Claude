import { Component, lazy, Suspense, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";

const load = () => import("./Report.tsx");

/** 最小的錯誤邊界，完整版在 ch29/app。 */
class Boundary extends Component<{ onRetry: () => void; children: ReactNode }, { failed: boolean }> {
  override state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  override render() {
    if (!this.state.failed) return this.props.children;
    return <button type="button" onClick={() => { this.props.onRetry(); this.setState({ failed: false }); }}>再試一次</button>;
  }
}

// 寫法一：lazy 放在模組最外層，官方文件的寫法。
const Fixed = lazy(load);
function Outside() {
  return <Boundary onRetry={() => {}}><Suspense fallback="載入中"><Fixed /></Suspense></Boundary>;
}

// 寫法二：重試時換一個新的 lazy。它要存在 state，不能在渲染時建立，否則每次渲染都是新元件。
function Renew() {
  const [Report, setReport] = useState(() => lazy(load));
  return <Boundary onRetry={() => setReport(() => lazy(load))}><Suspense fallback="載入中"><Report /></Suspense></Boundary>;
}

function App() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>打開</button>
      <div id="outside">{open && <Outside />}</div>
      <div id="renew">{open && <Renew />}</div>
    </>
  );
}
createRoot(document.getElementById("root")!, { onCaughtError() {} }).render(<App />); // 錯誤是故意的，不印出來
