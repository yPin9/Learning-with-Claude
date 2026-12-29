// Ch 30 的即時通知，多了一件事：把「連著沒有」說出去，而且每個分頁都要知道。
const EVENTS = "/api/events", NAME = "board-live", GAP = 500;
type Message = "changed" | "up" | "down" | "ask"; // ask：剛打開的分頁問負責的人現在怎麼樣

export function subscribe(notify: () => void, status: (up: boolean) => void): () => void {
  const over = new AbortController(), channel = new BroadcastChannel(NAME), soon = merged(notify, GAP);
  let missed = false, known: "up" | "down" | null = null; // known：我是負責連線的人時，最後一次說的話
  const tell = () => { if (document.hidden) missed = true; else soon(); };
  const say = (m: "changed" | "up" | "down") => {
    if (m !== "changed") known = m;
    channel.postMessage(m); // 頻道不會送回給自己，所以自己另外聽一次
    hear(m);
  };
  const hear = (m: Message) => {
    if (m === "changed") tell();
    else if (m === "ask") { if (known) channel.postMessage(known); }
    else status(m === "up");
  };
  channel.onmessage = (e: MessageEvent<Message>) => hear(e.data);
  channel.postMessage("ask");

  let shift: AbortController;
  const join = () => {
    shift = new AbortController();
    const { signal } = shift;
    navigator.locks.request(NAME, { signal }, () => connect(say, signal).finally(() => { known = null; }))
      .catch((e: unknown) => { if (!signal.aborted) throw e; });
  };
  join();
  const on = (type: string, run: () => void) => document.addEventListener(type, run, { signal: over.signal });
  on("visibilitychange", () => { if (!document.hidden && missed) { missed = false; soon(); } });
  on("freeze", () => shift.abort());
  on("resume", () => { join(); tell(); });
  return () => { over.abort(); shift.abort(); channel.close(); };
}

function connect(say: (m: "changed" | "up" | "down") => void, signal: AbortSignal): Promise<void> {
  return new Promise((done) => {
    let source: EventSource, timer: ReturnType<typeof setTimeout> | undefined, tries = 0;
    const open = () => {
      source = new EventSource(EVENTS);
      source.onopen = () => { tries = 0; say("up"); say("changed"); }; // 斷線期間漏了什麼沒有人知道，重問一次
      source.addEventListener("change", () => say("changed"));
      source.onerror = () => { source.close(); say("down"); timer = setTimeout(open, delay(tries++)); };
    };
    signal.addEventListener("abort", () => { source.close(); clearTimeout(timer); done(); }, { once: true });
    open();
  });
}

const delay = (tries: number) => Math.min(30_000, 1000 * 2 ** tries) * (0.5 + Math.random() / 2);

/** 第一次馬上做；之後 gap 毫秒內再來的，合併成最後一次。 */
function merged(run: () => void, gap: number): () => void {
  let waiting = false, again = false;
  return function go() {
    if (waiting) { again = true; return; }
    waiting = true;
    run();
    setTimeout(() => { waiting = false; if (again) { again = false; go(); } }, gap);
  };
}
