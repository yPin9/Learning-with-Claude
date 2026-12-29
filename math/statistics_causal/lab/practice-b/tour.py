"""把教材貼的輸出依序跑一遍。放在同一個程序裡，省掉重複載入套件的時間。"""
import runpy
import sys

HERE = "practice-b/"
STEPS = [("sheet.py", None, 0), ("reports.py", None, 0), ("solution.py", None, 0), ("rules.py", None, 0),
         ("check.py", HERE + "solution.py", 0), ("check.py", HERE + "starter.py", 1), ("check.py", "沒有這個檔案.py", 2)]
wrong = 0
for name, arg, want in STEPS:
    print(f"== {name} {arg or ''}".rstrip() + (f"（結束碼應該是 {want}）" if want else ""), flush=True)
    sys.argv = [name] + ([arg] if arg else [])
    code = 0
    try:
        runpy.run_path(HERE + name, run_name="__main__")
    except SystemExit as e:
        code = e.code or 0
    if code != want:
        wrong += 1
        print(f"結束碼是 {code}，應該是 {want}")
sys.exit(1 if wrong else 0)
