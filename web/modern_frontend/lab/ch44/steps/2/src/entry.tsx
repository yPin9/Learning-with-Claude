// 整張表單換成 React。行為照舊，連「失敗也清空」都照搬：先搬家，之後再決定要不要改。
import { useState, type SubmitEvent } from "react";
import { createRoot } from "react-dom/client";

const REQUIRED = ["room", "title", "date", "start", "end", "attendees", "dept", "ext", "cost", "purpose"];
const TEXT = [["title", "主旨"], ["date", "日期"], ["start", "起始時間"], ["end", "結束時間"], ["attendees", "人數"], ["dept", "部門代碼"], ["ext", "分機"], ["cost", "成本中心"], ["purpose", "用途說明"], ["note", "備註"]] as const;

function RequestForm() {
  const [message, setMessage] = useState("");
  async function submit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget, v = Object.fromEntries(new FormData(form)) as Record<string, string>;
    if (REQUIRED.some((k) => !v[k]) || !/^\d{4}\/\d{2}\/\d{2}$/.test(v.date!)) setMessage("E-4012 驗證失敗");
    else {
      const res = await fetch("/api/bookings", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ...v, date: v.date!.replaceAll("/", "-"), owner: "alice" }) });
      setMessage(res.ok ? "作業完成" : `${((await res.json()) as { code: string }).code} 作業失敗`);
    }
    form.reset();
  }
  return (
    <>
      <form id="f" noValidate onSubmit={(e) => void submit(e)}>
        <select id="room" name="room" aria-label="會議室" defaultValue="">
          <option value="">選擇空間</option>
          <option value="taipei">Taipei</option><option value="tokyo">Tokyo</option><option value="seoul">Seoul</option>
        </select>
        {TEXT.map(([name, label]) => <input key={name} name={name} placeholder={label} />)}
        <div />
        <div><button type="reset" className="btn" id="clear">清除</button> <button type="submit" className="btn" id="submit">送出</button></div>
      </form>
      <div className="msg" id="msg">{message}</div>
    </>
  );
}
createRoot(document.getElementById("form-island")!).render(<RequestForm />);
