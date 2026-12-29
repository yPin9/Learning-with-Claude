// @ts-check
/** @param {string} t */
const minutes = (t) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3));
/**
 * @param {string} start
 * @param {string} end
 */
export function duration(start, end) {
  return minutes(end) - minutes(start);
}
duration("10:00", 11);
