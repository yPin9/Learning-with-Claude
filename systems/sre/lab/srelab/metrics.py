"""指標：Counter、Gauge、Histogram，與 Prometheus 文字格式的輸出和解析。"""
import re
import threading


def _key(labels):
    return tuple(sorted((k, str(v)) for k, v in labels.items()))


def _fmt(labels):
    esc = lambda v: v.replace("\\", r"\\").replace('"', r"\"").replace("\n", r"\n")
    return "{" + ",".join(f'{k}="{esc(v)}"' for k, v in labels) + "}" if labels else ""


def _num(v):
    return "+Inf" if v == float("inf") else str(int(v)) if float(v).is_integer() else repr(float(v))


class Metric:
    def __init__(self, kind, name, help_, buckets=()):
        self.kind, self.name, self.help, self.buckets = kind, name, help_, tuple(buckets) + (float("inf"),)
        self.data, self.lock = {}, threading.Lock()

    def inc(self, n=1, **labels):
        assert self.kind != "counter" or n >= 0, "counter 只能往上加"
        with self.lock:
            k = _key(labels)
            self.data[k] = self.data.get(k, 0) + n

    def set(self, v, **labels):
        assert self.kind == "gauge"
        with self.lock:
            self.data[_key(labels)] = v

    def observe(self, v, **labels):
        assert self.kind == "histogram"
        with self.lock:
            row = self.data.setdefault(_key(labels), [[0] * len(self.buckets), 0.0])
            for i, b in enumerate(self.buckets):
                if v <= b:
                    row[0][i] += 1                   # 累積式：小於等於 b 的都算
            row[1] += v

    def samples(self):
        with self.lock:
            for k, v in sorted(self.data.items()):
                if self.kind != "histogram":
                    yield self.name, k, v
                    continue
                for b, c in zip(self.buckets, v[0]):
                    yield self.name + "_bucket", k + (("le", _num(b)),), c
                yield self.name + "_sum", k, v[1]
                yield self.name + "_count", k, v[0][-1]


class Registry:
    def __init__(self):
        self.metrics = []

    def _add(self, *a):
        m = Metric(*a)
        self.metrics.append(m)
        return m

    def counter(self, name, help_=""):
        return self._add("counter", name, help_)

    def gauge(self, name, help_=""):
        return self._add("gauge", name, help_)

    def histogram(self, name, help_="", buckets=(0.05, 0.1, 0.25, 0.5, 1, 2.5)):
        return self._add("histogram", name, help_, buckets)

    def expose(self):
        out = []
        for m in self.metrics:
            out += [f"# HELP {m.name} {m.help}", f"# TYPE {m.name} {m.kind}"]
            out += [f"{n}{_fmt(k)} {_num(v)}" for n, k, v in m.samples()]
        return "\n".join(out) + "\n"

    def series(self):
        """這個程式會讓監控系統存多少條時間序列。"""
        return sum(1 for m in self.metrics for _ in m.samples())


def parse(text):
    """文字格式 -> {(名稱, 標籤 tuple): 數值}。看不懂的行直接報錯，不默默略過。"""
    out = {}
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        m = re.fullmatch(r'([a-zA-Z_:][\w:]*)(?:\{(.*)\})? (\S+)', line)
        if not m:
            raise ValueError(f"看不懂的指標行：{line!r}")
        labels = tuple(sorted(re.findall(r'(\w+)="((?:[^"\\]|\\.)*)"', m[2] or "")))
        out[m[1], labels] = float(m[3])
    return out


def quantile(q, buckets):
    """用累積桶估第 q（0～1）分位，做法同 Prometheus 的 histogram_quantile：桶內假設均勻分布。

    buckets 是 [(上界, 累積次數)]，最後一個上界必須是 inf。沒有資料回 nan。
    """
    b = sorted(buckets)
    assert b and b[-1][0] == float("inf"), "少了 +Inf 桶"
    total = b[-1][1]
    if not total:
        return float("nan")
    rank, low, below = q * total, 0.0, 0
    for up, c in b:
        if c >= rank:
            if up == float("inf"):
                return low                            # 落在最後一桶：只能回最大的有限上界
            return low + (up - low) * (rank - below) / (c - below) if c > below else up
        low, below = up, c
