"""示範 lockfile 的雜湊在驗什麼：下載 uv.lock 記錄的 wheel 位元組（只放記憶體，不安裝），
重算 sha256 和 lockfile 比對。--tamper 會在比對前改掉一個位元組，模擬被竄改的檔案。

用法：python -I lock_hash_check.py UV_LOCK PACKAGE [--tamper]
"""

import hashlib
import sys
import tomllib
import urllib.request


def main() -> int:
    lock_path, name = sys.argv[1], sys.argv[2]
    tamper = "--tamper" in sys.argv
    lock = tomllib.load(open(lock_path, "rb"))
    pkg = next(p for p in lock["package"] if p["name"] == name)
    wheel = pkg["wheels"][0]
    algo, expected = wheel["hash"].split(":", 1)
    req = urllib.request.Request(wheel["url"], headers={"User-Agent": "lock-hash-demo/0.1"})
    data = bytearray(urllib.request.urlopen(req, timeout=30).read())
    if tamper:
        data[len(data) // 2] ^= 0x01  # 翻轉中間某個位元組的最低位元
    actual = hashlib.new(algo, data).hexdigest()
    print(f"{name} {pkg['version']}  {wheel['url'].rsplit('/', 1)[1]}  ({len(data)} bytes)")
    print(f"  lock   {algo}:{expected}")
    print(f"  actual {algo}:{actual}")
    ok = actual == expected
    print("  MATCH" if ok else "  MISMATCH: refuse to install")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
