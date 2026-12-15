"""解析 SWE-bench 的一筆 instance，說明每個欄位在評分中的角色。

用法：python -I inspect_instance.py <datasets-server /rows 回傳的 JSON> [--brief]
兩種來源都吃：princeton-nlp/SWE-bench_Verified（FAIL_TO_PASS 是「JSON 字串」）
與 SWE-bench/SWE-bench_Verified（FAIL_TO_PASS 是串列，另有 eval_script、image 等欄位）。
只讀資料、不執行資料裡的 patch 或 eval_script。
"""

import json
import re
import sys

ROLE = {  # 欄位 → 評分時誰用它
    "instance_id": "識別碼：<owner>__<repo>-<PR 編號>",
    "repo": "環境：要 clone 哪個 repo",
    "base_commit": "環境：checkout 到這個 commit 再交給 agent",
    "environment_setup_commit": "環境：用這個 commit 的依賴檔建 conda 環境（同一 version 共用）",
    "version": "環境：決定用哪一組安裝/測試指令",
    "problem_statement": "給 agent 看：issue 標題＋內文，這是唯一的任務描述",
    "hints_text": "預設不給：修法第一個 commit 之前的 issue 留言",
    "created_at": "汙染分析用：PR 建立時間",
    "patch": "不給 agent：開發者的修法（gold patch），只用來驗證這題可解",
    "test_patch": "不給 agent：PR 附帶的測試修改，評分時才套上",
    "FAIL_TO_PASS": "評分：修前失敗、修後必須通過的測試",
    "PASS_TO_PASS": "評分：修前修後都要通過的測試（抓回歸）",
    "difficulty": "Verified 專有：標註者估的修復時間",
    "eval_script": "SWE-bench 組織版專有：評分時在容器裡跑的整支腳本",
    "image": "SWE-bench 組織版專有：預建的評分映像檔",
    "log_parser": "SWE-bench 組織版專有：用哪個解析器把測試輸出變成 狀態表",
    "eval_type": "SWE-bench 組織版專有：評分模式",
}


def as_list(v):
    """princeton-nlp 版把串列存成 JSON 字串；SWE-bench 組織版是真的串列。"""
    return json.loads(v) if isinstance(v, str) else v


def files_in(diff: str) -> list[str]:
    return re.findall(r"^diff --git a/(\S+) b/", diff, re.M)


def main() -> None:
    path, brief = sys.argv[1], "--brief" in sys.argv
    data = json.load(open(path, encoding="utf-8"))
    for item in data["rows"]:
        if item["truncated_cells"]:
            sys.exit(f"資料被截斷：{item['truncated_cells']}（換用較小的 length 或 parquet）")
        row = item["row"]
        f2p, p2p = as_list(row["FAIL_TO_PASS"]), as_list(row["PASS_TO_PASS"])
        if brief:
            m = re.search(r": '>>>>> Start Test Output'\n(.*)\n: '>>>>> End", row.get("eval_script", ""))
            print(f"{row['instance_id']:<24} F2P={len(f2p):<3} P2P={len(p2p):<4} "
                  f"test_patch 檔案={files_in(row['test_patch'])}  測試指令={m.group(1) if m else None}")
            continue
        print(f"== {row['instance_id']}（{len(row)} 個欄位）")
        for k, v in row.items():
            shown = v if isinstance(v, list) else str(v).replace("\r", "").split("\n")[0]
            if isinstance(v, list):
                shown = f"list，{len(v)} 項"
            print(f"  {k:<25} {type(v).__name__:<4} {str(shown)[:42]:<43} {ROLE.get(k, '?')}")
        print(f"\n  FAIL_TO_PASS 原始型別：{type(row['FAIL_TO_PASS']).__name__}"
              f" → 解析後 {len(f2p)} 個測試；PASS_TO_PASS {len(p2p)} 個")
        print(f"  patch 改的檔案：     {files_in(row['patch'])}")
        print(f"  test_patch 改的檔案：{files_in(row['test_patch'])}")
        print(f"  兩者重疊：{sorted(set(files_in(row['patch'])) & set(files_in(row['test_patch'])))}")
        for t in f2p:
            print(f"  F2P  {t}")
        if "eval_script" in row:
            print("\n  eval_script 的評分骨架（只列關鍵行）：")
            for line in row["eval_script"].splitlines():
                if re.match(r"(git checkout|git apply|: '>>>>>|pytest|\./tests/runtests)", line):
                    print("    " + line)


if __name__ == "__main__":
    main()
