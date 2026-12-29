"""爛決策的分析：數字和示範一模一樣，多了一行「一年」。"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(p) for p in HERE.parents if (p / "case.py").exists()]
import case  # noqa: E402

spec = importlib.util.spec_from_file_location("model_answer", case.HERE / "solution" / "analysis.py")
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)


def analyze(d):
    out = model.analyze(d)
    return out | dict(year=13 * out["money"])
