"""登山社的器材借用（面試用的虛構題目）。"""
FREE_DAYS = 3
FEE_PER_DAY = 20


class Gear:
    def __init__(self):
        self.out = {}                       # 器材 → (社員, 借出日)
        self.waiting = {}                   # 器材 → [(社員, 登記時間), ...]

    def lend(self, item, member, day):
        if item in self.out:
            return False
        self.out[item] = (member, day)
        return True

    def queue(self, item, member, at):
        self.waiting.setdefault(item, []).append((member, at))

    def give_back(self, item, day):
        """歸還器材，回傳（逾期費用, 下一位社員或 None）。"""
        member, since = self.out.pop(item)
        late = (day - since).days - FREE_DAYS
        fee = max(late, 0) * FEE_PER_DAY
        line = self.waiting.get(item, [])
        if not line:
            return fee, None
        first = min(line, key=lambda x: x[1])
        line.remove(first)
        self.out[item] = (first[0], day)
        return fee, first[0]
