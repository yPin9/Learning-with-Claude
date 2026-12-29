# lab：小灶外送的資料工廠

`math/statistics_causal` 全課共用的實驗環境。公司、人物與所有數字都是虛構的，資料由 `stlab/world.py` 產生，不讀任何外部檔案。

```bash
cd math/statistics_causal/lab
uv sync                                   # Python 3.12 與 numpy、scipy、pandas、statsmodels，版本見 uv.lock
bash ch00/run.sh                          # 檢查環境
uv run python tests/check_est.py          # 估計式對答案，約 10 秒
uv run python tests/check_est.py --teeth  # 故意弄壞估計式，確認檢查會變紅，約一分鐘
```

| 目錄 | 內容 |
|---|---|
| `stlab/world.py` | 十二個資料產生器。機制全寫在裡面，等於答案卷，做完該章再讀 |
| `stlab/truth.py`、`reveal.py` | 封著的答案；`uv run python -m stlab.reveal 資料名 [參數=值]` 從命令列打開 |
| `stlab/est.py` | 估計式：平均、比例、比值、自助法、樣本數、多重比較、序貫、迴歸、工具變數、配對與加權、DiD、斷點、合成控制、存活、收縮、敏感度 |
| `stlab/sim.py` | 向量化的模擬迴圈與計分 |
| `stlab/dag.py` | 因果圖：d 分離、後門準則、最小調整集合 |
| `stlab/txt.py` | 文字版的表格、直方圖、折線、森林圖、散布圖 |
| `tests/check_est.py` | 每一支估計式對成熟套件、解析解或查得到的表 |
| `chNN/`、`practice-x/`、`final/` | 各章的腳本；`run.sh` 會印出教材裡貼的輸出 |

## 三行用法

```python
from stlab import est, world
df, truth = world.card_observational()   # df 是公司看得到的資料，truth 封著
print(est.diff(df.orders[df.card == 0], df.orders[df.card == 1]))
print(truth.open())                      # 先寫下估計值，再執行這一行
```

合成資料能證明「這個方法在這種機制下會怎樣」，不能證明真實世界長成這樣。
