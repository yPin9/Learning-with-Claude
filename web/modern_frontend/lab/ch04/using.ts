// using：離開區塊時自動收拾，不管是正常結束、return 還是丟例外。
const log: string[] = [];
function subscribe(room: string) {
  log.push(`訂閱 ${room}`);
  return { room, [Symbol.dispose]: () => { log.push(`取消 ${room}`); } };
}
function work(fail: boolean): string {
  using a = subscribe("Taipei");
  using b = subscribe("Tokyo");
  if (fail) throw new Error("中途出錯");
  return `${a.room}＋${b.room} 完成`;
}
log.push(work(false));
try { work(true); } catch (e) { log.push((e as Error).message); }
console.log(log.join(" → "));
