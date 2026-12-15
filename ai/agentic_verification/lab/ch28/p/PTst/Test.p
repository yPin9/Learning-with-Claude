// 兩台 worker、兩支手機（各記一筆）。maxTries = 1 表示手機從不逾時重送
fun Setup(mode: int, maxTries: int) {
  var store: Store;
  var workers: seq[Worker];
  store = new Store();
  workers += (0, new Worker((store = store, mode = mode)));
  workers += (1, new Worker((store = store, mode = mode)));
  new Client((workers = workers, id = 1, maxTries = maxTries));
  new Client((workers = workers, id = 2, maxTries = maxTries));
}

machine TestV1Quiet { start state Init { entry { Setup(1, 1); } } }
machine TestV2Quiet { start state Init { entry { Setup(2, 1); } } }
machine TestV2Retry { start state Init { entry { Setup(2, 2); } } }
machine TestV3Retry { start state Init { entry { Setup(3, 2); } } }

test tcV1Quiet [main=TestV1Quiet]: assert ExactlyOnce in { Store, Worker, Client, Timer, TestV1Quiet };
test tcV2Quiet [main=TestV2Quiet]: assert ExactlyOnce in { Store, Worker, Client, Timer, TestV2Quiet };
test tcV2Retry [main=TestV2Retry]: assert ExactlyOnce in { Store, Worker, Client, Timer, TestV2Retry };
test tcV3Retry [main=TestV3Retry]: assert ExactlyOnce in { Store, Worker, Client, Timer, TestV3Retry };
