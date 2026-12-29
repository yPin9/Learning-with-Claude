// 寫法二：把 api.ts 整個換成假的，檢查「有沒有用正確的參數呼叫」。
import { screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { cancelBooking } from "@app/api.ts";
import { MyList } from "@app/MyList.tsx";
import { backend, show } from "../support.tsx";

vi.mock("@app/api.ts", () => ({
  getRooms: async () => [],
  getBookings: async () => [{ id: 6, room: "taipei", title: "供應商來訪", date: "2026-12-02", start: "16:30", end: "18:00", owner: "yijun", bookedFor: null, version: 1 }],
  cancelBooking: vi.fn(async () => {}),
}));
test("假造模組", async () => {
  await backend();
  const { user } = show(<MyList />);
  await screen.findByText(/供應商來訪/);
  await user.click(screen.getByText("取消"));
  expect(cancelBooking).toHaveBeenCalledWith(6);
});
