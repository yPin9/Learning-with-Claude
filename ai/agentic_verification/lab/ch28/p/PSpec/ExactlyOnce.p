// 安全性：每筆花費最多套用一次（DUP），被 ack 過的花費一定還在帳本裡（LOST）
event eStoreWritten: seq[int];
event eAcked: int;

spec ExactlyOnce observes eStoreWritten, eAcked {
  var acked: set[int];
  var current: seq[int];
  start state Watching {
    on eStoreWritten do (applied: seq[int]) {
      var i: int;
      var seen: set[int];
      current = applied;
      while (i < sizeof(applied)) {
        assert !(applied[i] in seen), format("DUP: expense {0} applied twice: {1}", applied[i], applied);
        seen += (applied[i]);
        i = i + 1;
      }
      foreach (i in acked) {
        assert i in seen, format("LOST: expense {0} was acked but is gone: {1}", i, applied);
      }
    }
    on eAcked do (id: int) {
      acked += (id);
      assert Contains(current, id), format("LOST: expense {0} acked but not in {1}", id, current);
    }
  }
}
