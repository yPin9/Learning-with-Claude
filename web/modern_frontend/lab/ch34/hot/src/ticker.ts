// 沒有 React 的模組，自己寫熱更新的三件事：接受新版、交出舊值、清掉舊的副作用。
const el = document.querySelector("#ticker")!;
let seconds: number = import.meta.hot?.data.seconds ?? 0;
const timer = setInterval(() => { seconds += 1; el.textContent = `開著 ${seconds} 秒`; }, 1000);

if (import.meta.hot) {
  import.meta.hot.accept();
  import.meta.hot.dispose((data) => { data.seconds = seconds; clearInterval(timer); });
}
