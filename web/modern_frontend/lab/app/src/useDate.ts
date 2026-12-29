import { useState } from "react";

const TODAY = "2026-12-02"; // 案例的「今天」固定，和假後端一致

export function useDate(): [string, (d: string) => void] {
  return useState(TODAY);
}
