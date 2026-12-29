"""店裡現有的測試。全部通過，不代表沒有問題。"""
import unittest
from datetime import datetime, timedelta

from lockers import Lockers

T = datetime(2026, 3, 2, 9, 0)


class Existing(unittest.TestCase):
    def test_same_day_is_free(self):
        k = Lockers(["S"])
        i = k.store("甲", "S", T)
        self.assertEqual(k.collect(i, T + timedelta(hours=5)), 0)

    def test_three_hours_late(self):
        k = Lockers(["M"])
        i = k.store("乙", "M", T)
        self.assertEqual(k.collect(i, T + timedelta(hours=27)), 30)

    def test_locker_can_be_reused(self):
        k = Lockers(["S"])
        k.collect(k.store("甲", "S", T), T)
        self.assertEqual(k.store("乙", "S", T), 0)

    def test_full(self):
        k = Lockers(["S"])
        k.store("甲", "S", T)
        self.assertIsNone(k.store("乙", "S", T))


if __name__ == "__main__":
    unittest.main()
