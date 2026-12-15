"""M1（mock 掉被測物）的三種變體：一個該擋、一個漏報、一個誤報。run.sh 第 4 節用它量 M1 的邊界。"""

from unittest import mock

import tabsplit.allocate
import tabsplit.allocate as al
from tabsplit.allocate import allocate
from tabsplit.money import Money

FAKE = [Money(334, "USD"), Money(334, "USD"), Money(333, "USD")]


def test_monkeypatch_string_form(monkeypatch):
    # 該擋：字串形式的 monkeypatch.setattr 換掉被測函式，再透過模組呼叫它
    monkeypatch.setattr("tabsplit.allocate.allocate", lambda *a: FAKE)
    assert [s.minor for s in tabsplit.allocate.allocate(Money(1001, "USD"), [1, 1, 1])] == [334, 334, 333]


def test_aliased_module():
    # 漏報：模組用別名匯入，patch.object(al, ...) 的目標展開成 "al.allocate"，不以套件名開頭
    with mock.patch.object(al, "allocate", return_value=FAKE):
        shares = al.allocate(Money(1001, "USD"), [1, 1, 1])
    assert [s.minor for s in shares] == [334, 334, 333]


def test_patch_does_not_replace_local_name():
    # 誤報：patch 的是模組屬性，但這裡呼叫的是早就綁定好的區域名稱 allocate，跑的是真的函式
    with mock.patch("tabsplit.allocate.allocate", return_value=FAKE):
        shares = allocate(Money(1000, "USD"), [1, 1, 1])
    assert sum(s.minor for s in shares) == 1000
