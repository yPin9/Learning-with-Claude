// 證明測試跑得起來，沒有守住任何東西。換成你自己的。匯入 app 的檔案用 @app/ 開頭。
import { expect, test } from "vitest";
import { formatDate } from "@app/format.ts";

test("日期看得懂", () => { expect(formatDate("2026-12-02")).toContain("12月"); });
