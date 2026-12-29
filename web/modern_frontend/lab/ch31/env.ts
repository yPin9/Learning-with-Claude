// React 在載入的那一刻依 NODE_ENV 選版本，所以這個檔案要排在所有 import 的第一個。
process.env.NODE_ENV ??= "production";
