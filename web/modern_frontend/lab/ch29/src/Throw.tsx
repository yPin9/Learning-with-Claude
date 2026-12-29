// 在十個不同的地方丟出例外。每個元件平常顯示「正常」，按「動手」才壞。
import { startTransition, useActionState, useEffect, useState, useTransition } from "react";
import { note } from "./log.ts";

const boom = (): never => { throw new Error("壞了"); };
const later = () => new Promise<void>((r) => setTimeout(r, 20));
const Go = ({ run }: { run: () => void }) => <><p id="ok">正常</p><button type="button" onClick={run}>動手</button></>;

function Render() {
  const [bad, setBad] = useState(false);
  if (bad) { note("渲染一次"); boom(); }
  return <Go run={() => setBad(true)} />;
}
function Effect() {
  const [bad, setBad] = useState(false);
  useEffect(() => { if (bad) boom(); }, [bad]);
  return <Go run={() => setBad(true)} />;
}
function Updater() {
  const [, setN] = useState(0);
  return <Go run={() => setN(boom)} />;
}
const Handler = () => <Go run={boom} />;
const Timer = () => <Go run={() => { setTimeout(boom, 0); }} />;
const Async = () => <Go run={async () => { await later(); boom(); }} />;
function HookTransition() {
  const [, start] = useTransition();
  return <Go run={() => start(async () => { await later(); boom(); })} />;
}
const LooseTransition = () => <Go run={() => startTransition(async () => { await later(); boom(); })} />;
function Action() {
  const [, send] = useActionState(async () => { await later(); boom(); }, undefined);
  return <Go run={() => startTransition(() => send())} />;
}
/** 事件裡的錯想交給邊界：存進 state，讓下一次渲染去丟。 */
function Forward() {
  const [error, setError] = useState<Error | null>(null);
  if (error) throw error;
  return <Go run={async () => { try { await later(); boom(); } catch (e) { setError(e as Error); } }} />; // boom 只丟 Error
}
let tries = 0;
function Flaky() {
  const [bad, setBad] = useState(false);
  if (bad && tries++ === 0) boom();
  return <><Go run={() => startTransition(() => setBad(true))} />{bad && <p>後來好了</p>}</>;
}
export const CASES: Record<string, () => React.ReactNode> = {
  render: Render, effect: Effect, updater: Updater, handler: Handler, timer: Timer, async: Async,
  hook: HookTransition, loose: LooseTransition, action: Action, forward: Forward, self: Render, flaky: Flaky,
};
