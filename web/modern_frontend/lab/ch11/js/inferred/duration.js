const minutes = (t) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3));
export function duration(start, end) {
  return `${minutes(end) - minutes(start)} 分鐘`;
}
