# 現代前端學習筆記：TypeScript 與 React，從瀏覽器底層做到可以上線

> 給有工程底子、但沒寫過現代前端的人。學完要能獨立做出一個像樣的前端，並懂底層到足以審查別人的架構。

這門課從瀏覽器怎麼畫出一個畫面開始，接著系統地學 TypeScript，自己寫一個迷你 React，再回頭用真的 React 做介面、資料、伺服器端渲染、測試與上線。全課改造同一個產品：一塊「排程板」，它能用，但藏著 13 個問題，每一個都能用腳本重現。案例公司、人物與資料都是虛構的。

## 為什麼學這個？

- **前端是使用者唯一碰得到的程式**：後端全綠，畫面仍然可能停在前一天的資料，而監控看不見。
- **工具每年換，機制很少換**：事件迴圈、調和、快取失效、水合，學一次可以用十年。這門課先講機制，再講這一年的 API。
- **審查別人的架構需要底層**：「要不要用 Next.js」「要不要拆微前端」，答得好的人說得出每個選項讓瀏覽器多做了什麼。

## 先修知識

- 寫過至少一種程式語言，懂 HTTP 與 JSON（程度：寫過或改過後端 API）
- 看得懂 HTML 標籤與 CSS 選擇器（程度：能改別人的頁面）；React 與 TypeScript 從頭教
- 使用者體驗的判斷與設計系統治理在 [ux_leadership](../../product/ux_leadership/README.md)，本課只講怎麼實作；想用 Firebase 當後端，見 [firebase](../firebase/README.md)

## 課程地圖

### Part 0 — 全貌（Ch 0–1）
- [Ch 0 環境搭建：Node、Vite、TypeScript 與排程板 lab](./00-environment-setup.md)
- [Ch 1 全貌：按一下「後一天」，中間發生了什麼](./01-one-click-overview.md)

### Part 1 — 瀏覽器與語言（Ch 2–5）
- [Ch 2 瀏覽器渲染流程：從 HTML 到螢幕上的像素](./02-browser-rendering.md)
- [Ch 3 事件迴圈：一條執行緒怎麼排隊](./03-event-loop.md)
- [Ch 4 現代 JavaScript：閉包、參考、不可變更新與非同步](./04-modern-javascript.md)
- [Ch 5 模組：ESM、即時綁定、循環與 CommonJS 相容](./05-modules.md)
- [練習 A：不用框架的排程板](./practice-a-vanilla-board.md)

### Part 2 — TypeScript（Ch 6–11）
- [Ch 6 結構化型別與推論：TypeScript 比對的是形狀](./06-structural-typing.md)
- [Ch 7 窄化與可辨識聯集：讓不可能的狀態寫不出來](./07-narrowing.md)
- [Ch 8 泛型：把型別之間的關係寫下來](./08-generics.md)
- [Ch 9 條件型別與映射型別：用型別計算型別](./09-conditional-mapped-types.md)
- [Ch 10 執行期邊界：型別擋不住網路送來的東西](./10-runtime-validation.md)
- [Ch 11 tsconfig 與型別檢查的位置](./11-tsconfig.md)
- [練習 B：型別安全的 API 用戶端](./practice-b-typed-api-client.md)

### Part 3 — React 原理（Ch 12–18；前三章自己寫一個迷你 React）
- [Ch 12 迷你 React（一）：元素與第一次渲染](./12-mini-react-elements.md)
- [Ch 13 迷你 React（二）：調和與 key](./13-mini-react-reconciliation.md)
- [Ch 14 迷你 React（三）：hooks 與可中斷的渲染](./14-mini-react-hooks.md)
- [Ch 15 React 的渲染與提交](./15-render-and-commit.md)
- [Ch 16 狀態放哪裡](./16-where-state-lives.md)
- [Ch 17 Effect：和外部世界同步](./17-effects.md)
- [Ch 18 Context 與外部 store：誰該跟著重新渲染](./18-context-external-store.md)
- [練習 C：替迷你 React 加上 context 與 memo](./practice-c-extend-mini-react.md)

### Part 4 — 介面（Ch 19–24）
- [Ch 19 CSS 策略：層疊、範圍與產生方式](./19-css-strategies.md)
- [Ch 20 元件設計：組合、控制權與介面](./20-component-design.md)
- [Ch 21 表單：Actions、驗證與錯誤對應](./21-forms.md)
- [Ch 22 無障礙實作：鍵盤可用的排程格](./22-accessible-widgets.md)
- [Ch 23 動畫：不拖慢主執行緒的動態](./23-animation.md)
- [Ch 24 國際化：語言、時區與日期](./24-internationalization.md)
- [練習 D：可搜尋的會議室選單元件](./practice-d-room-picker.md)

### Part 5 — 資料（Ch 25–30）
- [Ch 25 非同步與競態：後到的不一定是新的](./25-async-race-conditions.md)
- [Ch 26 伺服器狀態與快取](./26-server-state-cache.md)
- [Ch 27 路由：網址也是狀態](./27-routing.md)
- [Ch 28 Suspense 與並行功能](./28-suspense-concurrency.md)
- [Ch 29 錯誤邊界與局部失敗](./29-error-boundaries.md)
- [Ch 30 即時更新：輪詢、SSE 與 WebSocket](./30-realtime-updates.md)
- [練習 E：排程板的資料層](./practice-e-data-layer.md)

### Part 6 — 伺服器與交付（Ch 31–35）
- [Ch 31 SSR、水合與串流](./31-ssr-hydration-streaming.md)
- [Ch 32 Server Components：程式碼留在伺服器](./32-server-components.md)
- [Ch 33 Server Functions 與安全邊界](./33-server-functions-security.md)
- [Ch 34 打包原理與建置工具](./34-bundlers.md)
- [Ch 35 套件大小與程式切割](./35-code-splitting.md)
- [練習 F：渲染策略與大小預算](./practice-f-rendering-strategy.md)

### Part 7 — 品質、維運與架構（Ch 36–45）
這一段每章相對獨立，可以依工作需要先讀。

- [Ch 36 測試金字塔：單元、元件與整合](./36-testing-pyramid.md)
- [Ch 37 端對端測試](./37-end-to-end-testing.md)
- [Ch 38 效能剖析與大量資料](./38-performance-profiling.md)
- [Ch 39 記憶化與 React Compiler](./39-react-compiler-memoization.md)
- [Ch 40 離線與 PWA](./40-offline-pwa.md)
- [Ch 41 前端安全：CSP、Trusted Types 與供應鏈](./41-frontend-security.md)
- [Ch 42 錯誤監測：從壓縮過的堆疊找回原始碼](./42-error-monitoring.md)
- [Ch 43 Monorepo 與微前端的取捨](./43-monorepo-microfrontends.md)
- [Ch 44 升級與遷移策略](./44-upgrades-migrations.md)
- [Ch 45 選擇框架](./45-choosing-a-framework.md)
- [Final Project：把排程板做到可以上線](./final-project-scheduling-board.md)

## 學習方式建議

1. **先預測，再執行**：每章的實驗都先寫下你認為會印出什麼。猜錯的地方最值得停下來。
2. **打開開發者工具**：用 `node tools/dev.ts` 開著排程板讀每一章，Network 與 Performance 面板常駐。
3. **先自己找問題**：`lab/answers/` 有 13 個問題的清單與修正版，做 Final 之前先別看。
4. **趕時間的讀法**：Ch 0、1、3、7、10、15–18、21、25–28、36，大約三分之一，足以開始做東西；其餘遇到再查。

## 版本與限制

- 本課在 2026 年 12 月以 React 19.3、TypeScript 7.1、Vite 8.4 寫成並實跑，版本鎖在 `lab/package-lock.json`。Next.js、Vue、Svelte 等沒有安裝，提到時依官方文件，標明「未實測」。
- 只在 macOS（Apple silicon）與 Chromium 161 上驗證。Safari 與 Firefox 的差異依官方支援資料。

## 精選資料庫

- **[react.dev](https://react.dev/learn)**：React 官方教學；「Escape Hatches」一節值得整段讀完，Part 3 以它為準
- **[TypeScript Handbook](https://www.typescriptlang.org/docs/handbook/intro.html)**：型別系統的官方說明，搭配 Part 2
- **[MDN](https://developer.mozilla.org/zh-TW/)**：瀏覽器 API 與相容性表格的日常查詢處
- **[HTML Standard](https://html.spec.whatwg.org/multipage/)**：事件迴圈與腳本載入的最終依據，Ch 2、Ch 3 會帶你讀其中幾段
