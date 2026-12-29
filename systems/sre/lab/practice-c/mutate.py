"""檢查器自己有沒有牙齒：把兩份會通過的作答各弄壞一處，每一處都必須被抓到。"""
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check import check                               # noqa: E402

R, U, P, D = "record.md", "updates.md", "postmortem.md", "decisions.csv"
BAD = [  # (說明, 用哪一份, 檔案, 原文, 改成)
    ("宣告時間和演練不符", "solution", R, "宣告：18:37", "宣告：18:32"),
    ("沒有影響", "solution", R, "影響：跨年場入場，", "影響：\n備註："),
    ("沒有人溝通", "solution", R, "- 18:37 溝通：宗翰\n", ""),
    ("指揮自己動手", "solution", R, "操作：詠晴", "操作：立安"),
    ("指揮晚八分鐘才有", "solution", R, "18:37 指揮", "18:45 指揮"),
    ("任務沒有期限", "solution", R, "18:51 前回報", "盡快"),
    ("任務沒有結果", "solution", R, "結果：資料庫等待消失", "結果："),
    ("做了卻沒有寫進任務", "solution", R, "- 18:48 詠晴｜關掉 18:10 打開的「即時重複票檢查」開關｜18:51 前回報｜結果：資料庫等待消失\n", ""),
    ("排到馬路沒有人管", "solution", R, "- 18:48 宗翰｜請場館保全把南門隊伍改排內側動線，不要排到馬路｜18:53 前回報｜結果：18:52 改好\n", ""),
    ("更新斷了 30 分鐘", "solution", R, "- 18:55 南門名單更新完，切離線；下次 19:05\n- 19:05 南門 470 人，在減少；下次 19:20\n", ""),
    ("少一則對外更新", "solution", U, None, ""),
    ("第一則太晚", "solution", U, "- 18:44 現場", "- 18:49 現場"),
    ("沒有說怎麼辦", "solution", U, "請留在原本的隊伍，不需要換門。", ""),
    ("沒有下次更新", "solution", U, "18:55 更新。", ""),
    ("承諾時間", "solution", U, "正在變快。", "十分鐘內會恢復。"),
    ("提到個人", "another", U, "我們正在處理", "小晴正在處理"),
    ("內部用語", "solution", U, "原因還在查", "資料庫很慢"),
    ("太早說恢復", "solution", U, "北門不用等了，南門還在排隊，正在變快", "兩個門的入場都恢復正常"),
    ("說得太輕", "solution", U, "兩個門的驗票都變慢", "部分驗票變慢"),
    ("沒有告訴被擋的人怎麼辦", "another", U, "擋下", "耽擱"),
    ("沒有收尾", "solution", U, "這是最後一次更新。", "19:40 更新。"),
    ("少報被擋的人", "another", P, "被擋下 24 人", "被擋下幾個人"),
    ("少報最多人數", "solution", P, "門外最多 851 人", "門外很多人"),
    ("消化完的時間不對", "solution", P, "隊伍 19:24 消化完", "隊伍 19:14 消化完"),
    ("怪人", "solution", P, "沒有先在一台平板試", "打開的工程師不夠仔細"),
    ("要大家小心", "solution", P, "掃描仍在 1 秒內完成", "以後要更小心"),
    ("反事實", "solution", P, "所以沒有做。", "應該早一點看圖。"),
    ("促成因素只剩兩項", "another", P, "- 南門網路擁擠，名單從 17:10 起就沒有更新，沒有人收到通知。\n", ""),
    ("沒有未知的事", "solution", P, "- 開關是誰、為什麼在 18:10 打開。沒有審查紀錄。\n- 南門網路是人多才擠，還是設備的問題。\n", ""),
    ("行動項沒有負責人", "solution", P, "｜立安｜2028", "｜全體｜2028"),
    ("行動項日期過了", "solution", P, "2028-01-14", "2027-12-14"),
    ("沒有防止類", "another", P, "- 防止｜", "- 偵測｜"),
    ("晚宣告又不說", "another", D, "18:37,圖,宣告,兩個門都有人說", "18:37,圖,,兩個門都有人說"),
    ("沒有演完", "solution", D, "19:20,場館,,隊伍快消化完。主辦單位照原定時間開演\n", ""),
]
BLIND = [  # 有問題，但程式看不出來。列出來，免得有人以為通過就是好
    ("有禮貌的怪罪", "solution", P, "沒有先在一台平板試", "作業過程缺乏應有的專業判斷"),
    ("編造任務的結果", "solution", R, "結果：18:52 改好", "結果：全場觀眾都很滿意"),
    ("決定沒有理由", "solution", D, "18:10 才打開的開關，值班可以直接關。", "憑感覺。"),
]
FINE = [  # 不一樣，但是合理，不能被擋
    ("指揮用綽號", "solution", R, "指揮：立安（本人說「好，我接」）", "指揮：阿立（確認）"),
    ("漏了更新，但檢討有承認", "another", None, "", ""),
    ("行動項只留兩項", "solution", P, "- 防止｜重複票檢查改成事後比對，不在掃描當下查資料庫｜冠宇｜2028-02-11｜資料庫停掉時，掃描仍在 1 秒內完成\n", ""),
    ("人數寫千分位以外的說法", "solution", P, "開演時還在外面 0 人", "開演時沒有人還在外面（0 人）"),
]


def result(base, name, old, new):
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(HERE / base, t, dirs_exist_ok=True)
        if name is None:                             # 拿掉兩則紀錄，並在檢討裡寫出來
            edits = [(R, "- 18:55 南門還有約 400 人；分流；下次 19:05\n- 19:05 剩不到一百人；關開關；下次 19:20\n", ""),
                     (P, "## 運氣好的地方", "- 18:48 到 19:20 內部沒有更新，記錄的位置沒有人。\n\n## 運氣好的地方")]
        elif old is None:                            # 只留頭尾兩則
            lines = (HERE / base / U).read_text(encoding="utf-8").splitlines(keepends=True)
            edits = [(U, x, "") for x in [y for y in lines if y.startswith("- ")][1:-1]]
        else:
            edits = [(name, old, new)]
        for f, a, b in edits:
            p = Path(t) / f
            s = p.read_text(encoding="utf-8")
            assert s.count(a) >= 1, f"找不到要改的字：{a[:20]}"
            p.write_text(s.replace(a, b, -1 if a == "擋下" else 1), encoding="utf-8")
        try:
            return [x for v in check(t).values() for x in v]
        except ValueError as e:
            return [str(e)]


def main():
    missed = [why for why, *rest in BAD if not result(*rest)]
    blocked = [(why, got) for why, *rest in FINE if (got := result(*rest))]
    print(f"[弄壞一處] {len(BAD)} 種，抓到 {len(BAD) - len(missed)} 種" + ("；漏掉：" + "、".join(missed) if missed else ""))
    print(f"[合理的不同寫法] {len(FINE)} 種，放行 {len(FINE) - len(blocked)} 種")
    for why, got in blocked:
        print(f"  誤擋　{why}：{got}")
    print("[程式看不到的] " + "、".join(why for why, *rest in BLIND if not result(*rest)) + " → 照樣通過")
    return 1 if missed or blocked else 0


if __name__ == "__main__":
    sys.exit(main())
