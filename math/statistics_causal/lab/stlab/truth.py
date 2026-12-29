"""封著的答案：先估，再打開。"""
import numpy as np


class Truth:
    def __init__(self, name, hidden=None, **values):
        self._name, self._values, self.hidden = name, values, hidden

    def __repr__(self):
        return f"<{self._name} 的答案還封著，{len(self._values)} 項；估完再呼叫 .open()>"

    def open(self):
        """回傳 {名稱: 真值}。"""
        return {k: self[k] for k in self._values}

    def __getitem__(self, key):
        v = self._values[key]
        v = v() if callable(v) else v  # 算得久的真值，打開時才算
        return float(v) if isinstance(v, np.floating) else v
