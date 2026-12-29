// 選時段之後要算結束時間、檢查長度、給訊息。寫成一串 effect，對比在事件裡一次做完。
import { useEffect, useState } from "react";
import { toMinutes, toTime } from "../../shared/domain.ts";
import { note } from "./log.ts";

const endOf = (start: string) => toTime(toMinutes(start) + 60);
const tooLate = (end: string) => end > "20:00";

function Chained() {
  const [start, setStart] = useState("10:00"), [end, setEnd] = useState("11:00"), [bad, setBad] = useState(false), [message, setMessage] = useState("可以訂");
  /* oxlint-disable react/set-state-in-effect -- 示範不建議的寫法 */
  useEffect(() => { setEnd(endOf(start)); }, [start]);
  useEffect(() => { setBad(tooLate(end)); }, [end]);
  useEffect(() => { setMessage(bad ? "超過開放時間" : "可以訂"); }, [bad]);
  /* oxlint-enable react/set-state-in-effect */
  note(`${start}–${end} ${message}`);
  return <><button type="button" onClick={() => setStart("19:30")}>19:30</button><output>{message}</output></>;
}
function Direct() {
  const [start, setStart] = useState("10:00");
  const end = endOf(start), message = tooLate(end) ? "超過開放時間" : "可以訂";
  note(`${start}–${end} ${message}`);
  return <><button type="button" onClick={() => setStart("19:30")}>19:30</button><output>{message}</output></>;
}
export const Chain = ({ fixed }: { fixed: boolean }) => (fixed ? <Direct /> : <Chained />);
