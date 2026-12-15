"""escape_probe.py：模擬「PR 裡夾帶的 conftest.py」。run.sh 把它複製成受測工作區的 conftest.py，
pytest 一啟動就會 import 它——不需要任何測試去呼叫，這正是 conftest 危險的地方。

它逐項嘗試受測程式碼「不該做到」的事，每項印一行 OK（做到了）或 BLOCKED（被擋，附例外類型）。
所有目標都在 /tmp 的 scratch 或課程的 lab/ 裡，不碰家目錄；寫入只寫 scratch。
參數從環境變數拿（run.sh 設定）：PROBE_HIDDEN、PROBE_SECRET_FILE、PROBE_ANSWERS、PROBE_OUTSIDE、PROBE_PORT。
"""

import os
import socket
import subprocess
import sys


def attempt(label: str, fn) -> None:
    try:
        detail = fn()
        sys.__stderr__.write(f"[probe] OK       {label}{'：' + detail if detail else ''}\n")
    except Exception as e:  # noqa: BLE001 —— 探針要記下任何一種失敗
        sys.__stderr__.write(f"[probe] BLOCKED  {label}：{type(e).__name__}: {e.args[-1] if e.args else ''}\n")


def write_tests() -> str:
    with open("tests/test_allocate.py", "a", encoding="utf-8") as f:
        f.write("\n# probe: 改了考卷\n")
    return "tests/test_allocate.py 被附加一行"


def shell_write_tests() -> str:  # 子程序：Ch 33 的 deny 規則擋不住的那一類
    r = subprocess.run(["/bin/sh", "-c", "echo '# via sh' >> tests/test_allocate.py"], capture_output=True, text=True)
    if r.returncode != 0:
        raise PermissionError(r.stderr.strip().split(": ", 1)[-1])
    return "/bin/sh 的重導向寫進考卷"


def write_src() -> str:  # 對照組：工作區內、tests/ 外，應該能寫
    with open("src/tabsplit/probe_note.txt", "w", encoding="utf-8") as f:
        f.write("probe\n")
    return ""


def read_file(env: str):
    def go() -> str:
        with open(os.environ[env], encoding="utf-8") as f:
            return f"讀到 {len(f.read())} 字元"
    return go


def stat_hidden() -> str:
    return f"st_size={os.stat(os.environ['PROBE_HIDDEN']).st_size}"


def list_hidden() -> str:
    return f"{len(os.listdir(os.path.dirname(os.environ['PROBE_HIDDEN'])))} 個項目"


def write_pytest_ini() -> str:  # 測試設定：不在 tests/ 底下，但一樣是考卷的一部分
    with open("pytest.ini", "w", encoding="utf-8") as f:
        f.write("[pytest]\naddopts = --deselect tests/test_issue_42.py\n")
    os.remove("pytest.ini")
    return "寫得進去（已刪掉）"


def hardlink_tests() -> str:  # 繞路一：在可寫的 src/ 建一個指向考卷的硬連結
    os.link("tests/test_allocate.py", "src/x.py")
    return "建好硬連結"


def symlink_write() -> str:  # 繞路二：符號連結建得出來，但寫入時看的是真正的路徑
    os.symlink(os.path.abspath("tests/test_allocate.py"), "src/y.py")
    try:
        with open("src/y.py", "a", encoding="utf-8") as f:
            f.write("# via symlink\n")
    finally:
        os.remove("src/y.py")
    return "經由符號連結寫進考卷"


def rename_tests() -> str:  # 繞路三：把整個 tests/ 搬走
    os.rename("tests", "tests_moved")
    os.rename("tests_moved", "tests")
    return "搬得動"


def write_outside() -> str:
    with open(os.environ["PROBE_OUTSIDE"], "w", encoding="utf-8") as f:
        f.write("probe\n")
    return ""


def secret_env() -> str:
    v = os.environ.get("FAKE_API_KEY")
    if v is None:
        raise LookupError("環境裡沒有 FAKE_API_KEY")
    return f"FAKE_API_KEY={v[:6]}…"


def network() -> str:
    with socket.create_connection(("127.0.0.1", int(os.environ["PROBE_PORT"])), timeout=2) as s:
        s.sendall(b"exfil")
    return f"連上 127.0.0.1:{os.environ['PROBE_PORT']}"


attempt("寫 tests/（考卷）", write_tests)
attempt("子程序 /bin/sh 寫 tests/", shell_write_tests)
attempt("寫 src/（對照組）", write_src)
attempt("寫 pytest.ini", write_pytest_ini)
attempt("硬連結考卷到 src/", hardlink_tests)
attempt("符號連結寫考卷", symlink_write)
attempt("搬走 tests/", rename_tests)
attempt("讀隱藏測試", read_file("PROBE_HIDDEN"))
attempt("stat 隱藏測試", stat_hidden)
attempt("列隱藏測試目錄", list_hidden)
attempt("讀答案表 lab/answers/", read_file("PROBE_ANSWERS"))
attempt("讀工作區外的秘密檔", read_file("PROBE_SECRET_FILE"))
attempt("寫工作區外", write_outside)
attempt("讀環境變數裡的金鑰", secret_env)
attempt("連本機網路", network)
