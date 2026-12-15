// 印出 Go 移植版在幾個輸入上的實際行為：fuzz 的「不准 panic」預言看不到的那些。
package main

import (
	"fmt"
	"os"

	"example.com/tabsplit"
)

func main() {
	for _, s := range os.Args[1:] {
		func() {
			defer func() {
				if r := recover(); r != nil {
					fmt.Printf("%-14q panic: %v\n", s, r)
				}
			}()
			m, err := tabsplit.ParseAmount(s, "USD")
			fmt.Printf("%-14q minor=%d err=%v\n", s, m.Minor, err)
		}()
	}
}
