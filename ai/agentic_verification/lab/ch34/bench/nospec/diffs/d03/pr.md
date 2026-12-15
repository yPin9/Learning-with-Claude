parse：簡化 for 子句的錯誤處理

`partition` 找不到分隔字時 tail 是空字串，後面的迴圈會自然處理；拿掉兩個額外的 raise，讓 parse_line 短一點。
