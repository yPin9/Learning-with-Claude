"""資料庫連線（示範用，沒有真的連線，只拿來分析）。"""
from contextlib import contextmanager


def query(sql, args=()): raise NotImplementedError("示範程式，不執行")


@contextmanager
def event_tx(tenant):
    """寫事件表的唯一入口：先設好交易上限（ADR-0019），離開時提交。"""
    query("SELECT set_config('transaction_timeout', ?, true)", ("event_tx_seconds",))
    yield


@contextmanager
def tx():
    """一般的短交易，離開時提交。"""
    yield
