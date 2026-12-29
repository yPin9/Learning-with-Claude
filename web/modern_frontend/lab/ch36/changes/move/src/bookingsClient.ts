// 重構：把和預約有關的請求收進一個物件。
export const bookings = {
  async cancel(id: number): Promise<void> {
    const res = await fetch(`/api/bookings/${id}`, { method: "DELETE" });
    if (!res.ok) throw new Error(`取消失敗（${res.status}）`);
  },
};
