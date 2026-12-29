import { act, renderHook, screen, waitFor, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { useBoard } from "@app/BoardContext.tsx";
import { BookingForm } from "@app/BookingForm.tsx";
import { MyList } from "@app/MyList.tsx";
import { useBookings } from "@app/useBookings.ts";
import { useLive } from "@app/useLive.ts";
import { backend, FakeEventSource, show } from "../support.tsx";

test("FE-01 慢的舊回應不能蓋掉新的", async () => {
  const { sent } = await backend({ latency: (_, path) => (path.includes("12-03") ? 150 : 10) });
  const { result, rerender } = renderHook(({ date }) => useBookings(date), { initialProps: { date: "2026-12-03" } });
  rerender({ date: "2026-12-04" });
  await waitFor(() => expect(result.current.bookings.map((b) => b.id)).toEqual([3, 4]));
  await act(() => new Promise((ok) => setTimeout(ok, 200))); // 等到 12/3 的回應也該到了
  expect(sent).toContain("/api/bookings?date=2026-12-03"); // 前提：12/3 真的問過
  expect(result.current.bookings.map((b) => b.id)).toEqual([3, 4]);
});

function NextDay() {
  const { setDate } = useBoard();
  return <button type="button" onClick={() => setDate("2026-12-03")}>到 12/3</button>;
}
test("FE-03 取消一筆，備註不能跑到別筆", async () => {
  await backend();
  const { user } = show(<><NextDay /><MyList /></>);
  await user.click(screen.getByRole("button", { name: "到 12/3" }));
  const meeting = (await screen.findByText(/週會/)).closest("li")!; // findByText 找到的一定在 li 裡
  await user.type(within(meeting).getByPlaceholderText("給自己的備註"), "帶投影片");
  await user.click(within(meeting).getByRole("button", { name: "取消" }));
  await waitFor(() => expect(screen.queryByText(/週會/)).toBeNull());
  expect(screen.getByText(/客戶簡報/)).toBeTruthy();
  expect(screen.queryByDisplayValue("帶投影片")).toBeNull();
});

test("FE-08 連按兩下送出，只訂一筆，而且說成功", async () => {
  const server = await backend({ latency: (method) => (method === "POST" ? 80 : 0) });
  const { user } = show(<BookingForm />);
  await screen.findByRole("option", { name: "Seoul" });
  await user.selectOptions(screen.getByLabelText("會議室"), "Seoul");
  await user.type(screen.getByLabelText("主旨"), "面談");
  await user.type(screen.getByLabelText("開始"), "16:00");
  await user.type(screen.getByLabelText("結束"), "17:00");
  await user.dblClick(screen.getByRole("button", { name: "送出" }));
  await screen.findByText(/訂好了|失敗/);
  await act(() => new Promise((ok) => setTimeout(ok, 150)));
  expect(server.calls.filter((c) => c.method === "POST")).toHaveLength(1);
  expect(screen.getByText("訂好了")).toBeTruthy();
});

test("FE-09 換了三天，還是只有一條即時連線", async () => {
  await backend();
  const { rerender, unmount } = renderHook(({ date }) => useLive(date, () => {}), { initialProps: { date: "2026-12-02" } });
  for (const date of ["2026-12-03", "2026-12-04", "2026-12-05"]) rerender({ date });
  expect(FakeEventSource.open.size).toBe(1);
  unmount();
  expect(FakeEventSource.open.size).toBe(0);
});
