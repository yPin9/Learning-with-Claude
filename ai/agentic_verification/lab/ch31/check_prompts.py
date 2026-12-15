"""Ch 31：凍結的每一次呼叫，都用 build_prompt.py 重組 prompt，比對 meta.tsv 記下的 sha256。

用法：python check_prompts.py <中性副本> <cases> <runs/ch31>
相同 = 凍結的判決確實是對「現在這份 cases/ 與 rubrics/」做的；不同就印出來並 exit 1。
"""

import hashlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_prompt import build  # noqa: E402

base, cases, runs = map(pathlib.Path, sys.argv[1:4])
n = bad = 0
for meta in sorted(runs.glob("*/meta.tsv")):
    for row in meta.read_text().splitlines()[1:]:
        f, rubric, cs, long, sha = row.split("\t")[:5]
        n += 1
        if hashlib.sha256(build(base, cases, rubric, cs.split(), long == "True").encode()).hexdigest() != sha:
            bad += 1
            print(f"不同：{meta.parent.name}/{f}")
print(f"{n} 次呼叫的 prompt 重組後與 meta.tsv 的 sha256 相同：{n - bad}/{n}")
sys.exit(1 if bad else 0)
