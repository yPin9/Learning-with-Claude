把人數上限搬到 api.py

人數上限屬於 API 的設定，和 port 等設定放在一起比較好找。allocate 改從 api 引入；api 對 allocate 的 import 移進函式裡，避免循環 import。
