"""社團現有的測試。全部通過，不代表沒有問題。"""
import unittest
from datetime import date, datetime

from app import Gear


class Existing(unittest.TestCase):
    def test_in_time_is_free(self):
        g = Gear(); g.lend("帳篷", "阿明", date(2026, 3, 2))
        self.assertEqual(g.give_back("帳篷", date(2026, 3, 5)), (0, None))

    def test_two_days_late(self):
        g = Gear(); g.lend("帳篷", "阿明", date(2026, 3, 2))
        self.assertEqual(g.give_back("帳篷", date(2026, 3, 7)), (40, None))

    def test_next_in_line(self):
        g = Gear(); g.lend("爐具", "丁", date(2026, 3, 2))
        g.queue("爐具", "Amy", datetime(2026, 3, 3, 9)); g.queue("爐具", "Ben", datetime(2026, 3, 3, 10))
        self.assertEqual(g.give_back("爐具", date(2026, 3, 4))[1], "Amy")

    def test_cannot_lend_twice(self):
        g = Gear(); g.lend("爐具", "丁", date(2026, 3, 2))
        self.assertFalse(g.lend("爐具", "Amy", date(2026, 3, 2)))
