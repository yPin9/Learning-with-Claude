"""自助洗衣店的取件櫃（面試用的虛構題目）。"""
from datetime import timedelta

FREE = timedelta(hours=24)
FEE_PER_HOUR = 10


class Lockers:
    def __init__(self, sizes):
        """sizes：每個櫃子的尺寸，例如 ["S", "M", "L"]。"""
        self.sizes = list(sizes)
        self.bags = {}                      # 櫃號 → (客人, 放進去的時間)

    def free_lockers(self):
        return [i for i in range(len(self.sizes)) if i not in self.bags]

    def store(self, customer, size, now):
        """放進放得下的最小櫃子，回傳櫃號；沒有位子回傳 None。"""
        fits = [i for i in self.free_lockers() if self.sizes[i] >= size]
        if not fits:
            return None
        best = min(fits, key=lambda i: self.sizes[i])
        self.bags[best] = (customer, now)
        return best

    def collect(self, locker, now):
        """取走袋子，回傳逾時費用。"""
        customer, since = self.bags.pop(locker)
        late = (now - since) - FREE
        if late <= timedelta(0):
            return 0
        return late.seconds // 3600 * FEE_PER_HOUR
