import { useData } from "./BoardContext.tsx";

const clock = new Intl.DateTimeFormat("zh-TW", { hour: "2-digit", minute: "2-digit", hourCycle: "h23" });

/** 斷線要說出來：畫面看起來一切正常，才是最危險的時候。 */
export function Connection() {
  const { lostAt } = useData();
  return <output id="connection">{lostAt === null ? "" : `即時更新中斷，畫面停在 ${clock.format(lostAt)}。連上之後會自動補上。`}</output>;
}
