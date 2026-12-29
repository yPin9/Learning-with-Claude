// 寫法三：照著 DOM 的結構找。
import { waitFor } from "@testing-library/react";
import { expect, test } from "vitest";
import { MyList } from "@app/MyList.tsx";
import { backend, show } from "../support.tsx";

test("結構", async () => {
  await backend();
  const { user } = show(<MyList />);
  await waitFor(() => expect(document.querySelectorAll("#mine > ul > li")).toHaveLength(1));
  await user.click(document.querySelector("#mine > ul > li > button")!); // 找不到時 user.click 會丟例外
  await waitFor(() => expect(document.querySelectorAll("#mine > ul > li")).toHaveLength(0));
});
