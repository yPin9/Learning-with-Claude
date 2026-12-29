// 這裡寫頁面。伺服器一定會渲染它；瀏覽器要不要也渲染一次，由你決定。
export type PageData = { today: string };

export function Document({ data }: { data: PageData }) {
  return (
    <html lang="zh-Hant-TW">
      <head>
        <meta charSet="utf-8" />
        <title>會議室介紹｜北辰設計</title>
      </head>
      <body>
        <h1>北辰設計的會議室</h1>
        <p>{data.today}</p>
      </body>
    </html>
  );
}
