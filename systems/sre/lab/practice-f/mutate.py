"""把示範解答各弄壞一個地方，看檢查器抓不抓得到。要先有叢集；全部約 10 分鐘，不在 run.sh 裡。

    bash cluster/up.sh sre-practice-f && uv run python practice-f/mutate.py [編號 …]
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GOOD = (HERE / "solution/app.yaml").read_text(encoding="utf-8")


def swap(old, new, n=None, part=None):
    """part 是 0（訂單那半）或 1（座位那半）；沒有換到東西就報錯，免得「弄壞」其實沒壞。"""
    def go(text):
        cut = text.index("kind: Deployment\nmetadata: {name: seat}")
        halves = [text[:cut], text[cut:]]
        for i in (0, 1) if part is None else (part,):
            assert re.search(old, halves[i]), f"找不到要換的東西：{old}"
            halves[i] = re.sub(old, new, halves[i])
        return "".join(halves)
    return go


def chain(*fs):
    def go(text):
        for f in fs:
            text = f(text)
        return text
    return go


NO_SPREAD = swap(r"      topologySpreadConstraints:(?:.*\n)(?:      [- ] .*\n){4,5}", "")
NO_PDB = lambda text: "\n---\n".join(d for d in text.split("\n---\n") if "kind: PodDisruptionBudget" not in d)
TWO = swap(r"replicas: 3", "replicas: 2")
BREAKS = [
    ("PDB 等於份數", swap(r"maxUnavailable: 1  .*", "minAvailable: 3", part=0)),
    ("沒有 PDB、沒有分散、各 2 份", chain(TWO, NO_SPREAD, NO_PDB)),
    ("只有 1 份座位服務", swap(r"replicas: 3", "replicas: 1", part=1)),
    ("訂單的「活著嗎」去問座位服務", swap(r"path: /healthz, port: http\}\n          initialDelaySeconds: 10\n          periodSeconds: 10\n          timeoutSeconds: 3\n          failureThreshold: 6",
                                         "path: /, port: http}\n          periodSeconds: 2\n          failureThreshold: 3", part=0)),
    ("訂單的「能接客嗎」去問座位服務", swap(r"path: /readyz", "path: /", part=0)),
    ("更新時可以全部一起停", swap(r"maxSurge: 1, maxUnavailable: 0", "maxSurge: 0, maxUnavailable: 100%", part=0)),
    ("訂單沒有「能接客嗎」", swap(r"        readinessProbe:.*\n.*/readyz.*\n.*\n.*\n", "", part=0)),
    ("等座位服務 2 秒、不重試，座位也不自己下線", chain(swap(r"--down-timeout=0.8", "--down-timeout=2", part=0), swap(r"--down-retries=1", "--down-retries=0", part=0),
                                                        swap(r"path: /, port: http", "path: /readyz, port: http", part=1))),
    ("CPU 請求 3 顆", swap(r"cpu: 50m", "cpu: 3", part=0)),
    ("寬限 1 秒，比多接的 5 秒短", swap(r"terminationGracePeriodSeconds: 20", "terminationGracePeriodSeconds: 1")),
    ("不多接，收到通知就停", swap(r"        - --drain=5.*\n", "")),
    ("分散規則沒寫 nodeTaintsPolicy", swap(r"        nodeTaintsPolicy: Honor.*\n", "")),
    ("映像檔標籤打錯", swap(r"kaiyan/svc:v1", "kaiyan/svc:v2", part=1)),
    ("兩條 PDB 選到同一批 Pod", swap(r"selector: \{matchLabels: \{app: seat\}\}\n$", "selector: {matchLabels: {app: order}}\n", part=1)),
    ("PDB 用三年前的 apiVersion", swap(r"apiVersion: policy/v1\n", "apiVersion: policy/v1beta1\n", part=0)),
]


def shorten(line):
    """拿掉每次不同的 Pod 名稱與暫存路徑。"""
    line = re.sub(r'from "[^"]+": ', "", re.sub(r'pods/"[^"]+" -n "[^"]+"', "pods/…", line))
    return line if len(line) <= 110 else line[:110] + "…"


def main():
    pick = [int(x) for x in sys.argv[1:]] or range(1, len(BREAKS) + 1)
    todo, caught = [(i, *BREAKS[i - 1]) for i in pick], 0
    with tempfile.TemporaryDirectory() as tmp:
        for k in range(0, len(todo), 5):
            files = []
            for i, _, fn in todo[k:k + 5]:
                files.append(Path(tmp) / f"{i}.yaml")
                files[-1].write_text(fn(GOOD), encoding="utf-8")
            r = subprocess.run([sys.executable, str(HERE / "check.py"), *map(str, files)], capture_output=True, text=True)
            blocks = re.split(r"(?m)^(?=PASS|FAIL|沒有量到)", r.stdout)[1:]
            assert len(blocks) == len(files), r.stdout + r.stderr
            for (i, text, _), b in zip(todo[k:k + 5], blocks):
                caught += b.startswith("FAIL")
                why = [ln.strip() for ln in b.splitlines()[1:] if "✗" in ln] or [next((ln.strip() for ln in b.splitlines() if "全程 SLI" in ln), b.splitlines()[1].strip())]
                print(f"{i:>2} {b.split()[0]}　{text}\n" + "\n".join(f"      {w}" for w in map(shorten, why)), flush=True)
    print(f"弄壞 {len(todo)} 種，抓到 {caught} 種")


if __name__ == "__main__":
    main()
