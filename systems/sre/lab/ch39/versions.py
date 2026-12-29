"""放進容器裡跑的小服務，用環境變數扮演不同的「版本」。

ERROR=0.06     每 100 筆錯 6 筆，其他都正常
DIE_AFTER=6    啟動 6 秒後整個當掉
其他參數和 srelab.svc 一樣。
"""
import os
import random
import threading

from srelab import svc

start = svc.Service.__init__


def init(self, *a, **k):
    start(self, *a, **k)
    self.fault["error"], self.rng = float(os.environ.get("ERROR", 0)), random.Random()


svc.Service.__init__ = init
if "DIE_AFTER" in os.environ:
    threading.Timer(float(os.environ["DIE_AFTER"]), os._exit, (1,)).start()
svc.main()
