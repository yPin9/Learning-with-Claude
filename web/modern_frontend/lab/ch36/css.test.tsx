import css from "@app/style.css?raw";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { App } from "@app/App.tsx";
import { backend } from "./support.tsx";

test("取消一筆預約（樣式表有放進去）", async () => {
  await backend();
  const style = document.createElement("style"), user = userEvent.setup();
  style.textContent = css;
  document.head.append(style);
  render(<App />);
  const item = (await screen.findAllByRole("listitem")).find((li) => li.textContent?.includes("供應商來訪"))!; // 找不到的話下一行就會失敗
  const button = within(item).getByRole("button", { name: "取消" });
  expect(getComputedStyle(document.querySelector("#board")!).zIndex).toBe("1"); // 樣式真的有套用
  expect(button.getBoundingClientRect().width).toBe(0); // 但每個元素的大小都是 0
  await user.click(button);
  await waitFor(() => expect(screen.queryByRole("listitem")).toBeNull());
});
