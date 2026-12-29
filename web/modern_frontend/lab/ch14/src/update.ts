/** 迷你版只有一種更新，直接做。real/ 底下有真 React 的版本。 */
export function update(_mode: string, change: () => void): void { change(); }
