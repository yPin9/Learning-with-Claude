// Ch 28：Ch 22 帳本服務的 P 模型。mode 1 = 讀-改-寫，2 = compare-and-set，3 = CAS + 冪等
type tSnap = (ver: int, applied: seq[int]);

event eRecord: (client: Client, id: int);        // 手機 -> worker：記一筆
event eRecordResp: int;                          // worker -> 手機：ok
event eGet: Worker;                              // worker -> store：讀帳本
event eGetResp: tSnap;
event ePut: (w: Worker, value: seq[int]);        // 無條件寫入（v1）
event eCas: (w: Worker, ver: int, value: seq[int]);  // 版本相符才寫（v2/v3）
event eWriteResp: bool;
event eStartTimer;
event eTimeOut;

machine Store {
  var ver: int;
  var applied: seq[int];
  start state Serve {
    on eGet do (w: Worker) {
      send w, eGetResp, (ver = ver, applied = applied);
    }
    on ePut do (req: (w: Worker, value: seq[int])) {
      Commit(req.value);
      send req.w, eWriteResp, true;
    }
    on eCas do (req: (w: Worker, ver: int, value: seq[int])) {
      if (req.ver == ver) {
        Commit(req.value);
        send req.w, eWriteResp, true;
      } else {
        send req.w, eWriteResp, false;
      }
    }
  }
  fun Commit(value: seq[int]) {
    ver = ver + 1;
    applied = value;
    announce eStoreWritten, applied;   // 給規格監視器看，不是網路訊息
  }
}

machine Worker {
  var store: Store;
  var mode: int;
  start state Init {
    entry (input: (store: Store, mode: int)) {
      store = input.store;
      mode = input.mode;
      goto Serve;
    }
  }
  state Serve {
    on eRecord do (req: (client: Client, id: int)) {
      var snap: tSnap;
      var value: seq[int];
      var ok: bool;
      while (true) {
        send store, eGet, this;
        receive { case eGetResp: (r: tSnap) { snap = r; } }
        if (mode == 3 && Contains(snap.applied, req.id)) {
          break;                                   // 之前某次已經寫進去了
        }
        value = snap.applied;
        value += (sizeof(value), req.id);
        if (mode == 1) {
          send store, ePut, (w = this, value = value);
        } else {
          send store, eCas, (w = this, ver = snap.ver, value = value);
        }
        receive { case eWriteResp: (r: bool) { ok = r; } }
        if (ok) {
          break;
        }
      }
      send req.client, eRecordResp, req.id;
    }
  }
}

machine Client {
  var workers: seq[Worker];
  var id: int;
  var tries: int;
  var maxTries: int;
  var timer: Timer;
  start state Init {
    entry (input: (workers: seq[Worker], id: int, maxTries: int)) {
      workers = input.workers;
      id = input.id;
      maxTries = input.maxTries;
      timer = new Timer(this);
      goto Waiting;
    }
  }
  state Waiting {
    entry {
      tries = tries + 1;
      send choose(workers), eRecord, (client = this, id = id);   // 負載平衡器隨機挑一台
      if (tries < maxTries) {
        send timer, eStartTimer;
      }
    }
    on eTimeOut goto Waiting;          // 逾時：重新進入 Waiting，也就是重送
    on eRecordResp do (rid: int) {
      announce eAcked, id;
      goto Acked;
    }
  }
  state Acked {
    ignore eRecordResp, eTimeOut;
  }
}

// 逾時不是真的計時：要不要觸發由 checker 選（$），什麼時候送達由排程決定
machine Timer {
  var client: Client;
  start state Init {
    entry (c: Client) {
      client = c;
    }
    on eStartTimer do {
      if ($) {
        send client, eTimeOut;
      }
    }
  }
}

fun Contains(s: seq[int], x: int): bool {
  var i: int;
  while (i < sizeof(s)) {
    if (s[i] == x) {
      return true;
    }
    i = i + 1;
  }
  return false;
}
