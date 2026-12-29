// 寫法一：後端是真的假後端，用使用者看得到的名字找，檢查使用者看得到的結果。
import { screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { MyList } from "@app/MyList.tsx";
import { backend, show } from "../support.tsx";

test("行為", async () => {
  await backend();
  const { user } = show(<MyList />);
  const item = (await screen.findAllByRole("listitem")).find((li) => li.textContent?.includes("供應商來訪"))!; // 找不到的話下一行就會失敗
  await user.click(within(item).getByRole("button", { name: "取消" }));
  await waitFor(() => expect(screen.queryByText(/供應商來訪/)).toBeNull());
});
