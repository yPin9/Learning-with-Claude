"""從外面連一次，讀對方真的拿出來的憑證還剩幾天。整條鏈都看，回報最早到期的那一張。
python -m ch32.check_cert 主機 埠 [--ca 檔案] [--name 名稱] [--warn 天數]：0 足夠／1 快到期或已經不能用／2 沒有量到
沒有參數時跑示範：用 openssl 造一個自己的憑證機構，起本機的 TLS 服務。"""
import argparse
import os
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

OK, BAD, UNKNOWN = 0, 1, 2
WHY = {10: "憑證已經過期", 18: "自簽憑證，不被信任", 19: "鏈上有不被信任的憑證", 20: "找不到簽發者", 62: "名稱不符"}


def not_after(der):
    """憑證內容 → 到期的時刻。標準函式庫沒有公開的解析方法，借用 openssl。"""
    out = subprocess.run(["openssl", "x509", "-inform", "DER", "-noout", "-enddate", "-subject"], input=der, capture_output=True, check=True).stdout.decode()
    end, subject = out.strip().split("\n")
    return ssl.cert_time_to_seconds(end.split("=", 1)[1]), subject.replace(" ", "").rsplit("CN=", 1)[-1]


def check(host, port, ca=None, name=None, warn=21, timeout=3):
    """回傳 (結束碼, 說明)。連不上就是沒有量到，不能當成沒事。"""
    ctx = ssl.create_default_context(cafile=ca)
    try:
        with socket.create_connection((host, port), timeout) as raw, ctx.wrap_socket(raw, server_hostname=name or host) as s:
            chain = [not_after(c) for c in s.get_verified_chain()]
    except ssl.SSLCertVerificationError as e:
        return BAD, WHY.get(e.verify_code, e.verify_message)
    except (OSError, ssl.SSLError) as e:
        return UNKNOWN, f"沒有量到：{type(e).__name__}"
    end, who = min(chain)
    left = (end - time.time()) / 86400
    text = f"剩 {left:.0f} 天，最早到期的是 {who}"
    return (OK if left > warn else BAD), text


# ---- 以下是示範 ----
class Ca:
    def __init__(self, d, days):
        self.d, self.cert, self.key = Path(d), Path(d) / "ca.pem", Path(d) / "ca.key"
        (self.d / "ca.cnf").write_text("[req]\ndistinguished_name=n\nx509_extensions=v\nprompt=no\n[n]\nCN=kaiyan-internal-ca\n[v]\nbasicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign\nsubjectKeyIdentifier=hash\n")
        self.ssl("req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", self.key, "-out", self.cert, "-days", days, "-config", self.d / "ca.cnf")

    def ssl(self, *a):
        r = subprocess.run(["openssl", *map(str, a)], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr[-300:])

    def issue(self, out, days, name="gate.kaiyan.example"):
        """簽一張伺服器憑證；檔案裡同時放私鑰，方便一次換掉。"""
        key, csr, ext, crt = (self.d / f"t.{x}" for x in ("key", "csr", "ext", "crt"))
        ext.write_text(f"subjectAltName=DNS:{name}\nextendedKeyUsage=serverAuth\nauthorityKeyIdentifier=keyid\n")
        self.ssl("req", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", csr, "-subj", f"/CN={name}")
        self.ssl("x509", "-req", "-in", csr, "-CA", self.cert, "-CAkey", self.key, "-set_serial", time.time_ns(), "-days", days, "-extfile", ext, "-out", crt)
        Path(out).write_text(crt.read_text() + key.read_text())


class Gate:
    """一台閘口服務：啟動時把憑證讀進記憶體，之後不再看檔案。"""

    def __init__(self, pem):
        self.pem, self.ctx = pem, ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.reload()
        self.sock = socket.create_server(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def reload(self):
        self.ctx.load_cert_chain(self.pem)

    def _serve(self):
        while True:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            try:
                with self.ctx.wrap_socket(c, server_side=True) as s:
                    s.recv(1)
            except (OSError, ssl.SSLError):
                pass


def on_disk(pem):
    der = ssl.PEM_cert_to_DER_cert(Path(pem).read_text().split("-----BEGIN PRIVATE")[0].split("-----BEGIN RSA")[0])
    return f"檔案上寫剩 {(not_after(der)[0] - time.time()) / 86400:.0f} 天"


def demo():
    with tempfile.TemporaryDirectory() as d:
        ca, bad = Ca(d, 400), []

        def show(step, gate, want, c=ca, name="gate.kaiyan.example", disk=True):
            code, text = check("127.0.0.1", gate.port if gate else 1, c.cert, name)
            word = {OK: "通過", BAD: "變紅", UNKNOWN: "沒量到"}[code]
            print(f"  {step}\n      {on_disk(gate.pem) + '；' if gate and disk else ''}連線看到：{text} → {word}")
            if code != want:
                bad.append(step)
        a_pem, b_pem = os.path.join(d, "a.pem"), os.path.join(d, "b.pem")
        for p in (a_pem, b_pem):
            ca.issue(p, 2)
        a, b = Gate(a_pem), Gate(b_pem)
        print("[換憑證的下午] 兩台閘口服務，憑證剩兩天；少於 21 天算紅燈")
        show("換之前，第一台", a, BAD)
        for p in (a_pem, b_pem):
            ca.issue(p, 90)
        show("兩台的檔案都換好了，更新工作回報成功", a, BAD)
        a.reload()
        show("第一台重新載入", a, OK)
        show("第二台忘了", b, BAD)
        b.reload()
        show("第二台也重新載入", b, OK)
        print("[其他要會變紅的]")
        a.sock.close()
        show("第一台關機了", None, UNKNOWN)
        show("連對地方，名稱不對", b, BAD, name="gate2.kaiyan.example", disk=False)
        os.mkdir(os.path.join(d, "old"))
        ca2 = Ca(os.path.join(d, "old"), 12)
        c_pem = os.path.join(d, "c.pem")
        ca2.issue(c_pem, 90)
        show("伺服器憑證是新的，簽它的那一張快到期了", Gate(c_pem), BAD, c=ca2)
        if bad:
            sys.exit(f"和預期不同：{bad}")


if __name__ == "__main__":
    if not shutil.which("openssl"):
        print("沒有測：找不到 openssl", file=sys.stderr)
        sys.exit(77)
    if len(sys.argv) == 1:
        demo()
    else:
        p = argparse.ArgumentParser()
        p.add_argument("host"), p.add_argument("port", type=int), p.add_argument("--ca"), p.add_argument("--name"), p.add_argument("--warn", type=int, default=21)
        o = p.parse_args()
        code, text = check(o.host, o.port, o.ca, o.name, o.warn)
        print(text)
        sys.exit(code)
