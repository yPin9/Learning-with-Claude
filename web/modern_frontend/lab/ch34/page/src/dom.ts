export function items(selector: string, labels: string[], onPick: () => void): void {
  const list = document.querySelector(selector)!;
  list.replaceChildren(...labels.map((label) => {
    const li = document.createElement("li"), button = document.createElement("button");
    button.textContent = label;
    button.addEventListener("click", onPick);
    li.append(button);
    return li;
  }));
}
