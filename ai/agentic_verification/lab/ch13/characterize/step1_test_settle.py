"""Feathers 的第一步：不知道它會做什麼，就先寫一個一定會失敗的斷言，讓失敗訊息告訴你。"""

from tabsplit.settle import settle


def test_x():
    assert settle({"a": 100, "b": -100, "c": 50, "d": -50}) is None
