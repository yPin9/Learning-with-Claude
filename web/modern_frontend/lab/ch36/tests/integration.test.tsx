import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { App } from "@app/App.tsx";
import { backend } from "../support.tsx";

test("選時段、送出，板子與清單都看得到", async () => {
  await backend();
  const user = userEvent.setup();
  render(<App />);
  await screen.findByRole("option", { name: "Seoul" });
  await user.selectOptions(screen.getByLabelText("會議室"), "Seoul");
  await user.type(screen.getByLabelText("主旨"), "面談");
  await user.type(screen.getByLabelText("開始"), "16:00");
  await user.type(screen.getByLabelText("結束"), "17:00");
  await user.click(screen.getByRole("button", { name: "送出" }));
  expect(await screen.findAllByText(/面談/)).toHaveLength(2); // 一個在板子上，一個在「這天由我訂的」
});

test("FE-06 一筆壞資料，不能賠上整頁", async () => {
  await backend({ seed: "dirty" });
  const user = userEvent.setup();
  render(<App />);
  await user.click(await screen.findByRole("button", { name: "後一天" }));
  await waitFor(() => expect(screen.getAllByText(/客戶簡報/).length).toBeGreaterThan(0));
  expect(screen.getByRole("heading", { name: "排程板" })).toBeTruthy();
});

test("FE-13 換日期的空窗裡，不能掛著前一天的預約", async () => {
  await backend({ latency: 60 });
  const user = userEvent.setup();
  render(<App />);
  const board = (await screen.findByText(/專案週報/)).closest("section")!; // 預約區塊一定在板子的 section 裡
  await user.click(screen.getByRole("button", { name: "後一天" }));
  expect(screen.getByText(/12月3日/)).toBeTruthy();
  expect(within(board).queryByText(/專案週報/)).toBeNull();
  expect(await within(board).findByText(/週會/)).toBeTruthy();
});
