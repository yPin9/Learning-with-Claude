import { Component, type ReactNode } from "react";

type Props = {
  /** 壞掉時告訴使用者是哪一塊。 */
  name: string;
  /** 這一塊畫面靠哪些資料。其中一個換了，就值得再試一次。 */
  resetKeys?: readonly unknown[];
  /** 按「再試一次」時順便做的事，例如重抓資料。 */
  onRetry?: () => void;
  /** 換掉預設的說明。 */
  fallback?: (retry: () => void) => ReactNode;
  children: ReactNode;
};
type State = { failed: boolean };

/** React 目前只有 class 元件能接住渲染時的例外，所以全 app 只寫這一個。 */
export class ErrorBoundary extends Component<Props, State> {
  override state: State = { failed: false };
  static getDerivedStateFromError(): State { return { failed: true }; }

  override componentDidUpdate(prev: Props, before: State) {
    // 要「這次更新之前就壞著」才重設。剛壞的那一次也重設的話，會白白多壞一輪。
    // oxlint-disable-next-line react/no-did-update-set-state -- 有條件，最多多渲染一次；從 props 推導會在同一次渲染裡重複丟出
    if (this.state.failed && before.failed && changed(prev.resetKeys, this.props.resetKeys)) this.setState({ failed: false });
  }
  retry = () => {
    this.props.onRetry?.();
    this.setState({ failed: false });
  };
  override render() {
    if (!this.state.failed) return this.props.children;
    if (this.props.fallback) return this.props.fallback(this.retry);
    return (
      <div role="alert" className="failed">
        <p>{this.props.name}暫時無法顯示，其他部分可以照常使用。</p>
        <button type="button" onClick={this.retry}>再試一次</button>
      </div>
    );
  }
}
const changed = (a: readonly unknown[] = [], b: readonly unknown[] = []) => a.length !== b.length || a.some((v, i) => !Object.is(v, b[i]));
