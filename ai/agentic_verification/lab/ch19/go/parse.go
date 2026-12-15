// Package tabsplit 是 Python 版 tabsplit/parse.py 與 money.parse_amount 的 Go 移植，
// 照「agent 逐行翻譯」的方式寫：結構和 Python 一一對應，連行為上的毛病一起搬過來。
package tabsplit

import (
	"fmt"
	"math/big"
	"strconv"
	"strings"
)

// 每種幣別的小數位數（ISO 4217）。
var Exponent = map[string]int{"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}

type Money struct {
	Minor    int64 // 以最小單位計，例如 USD 12.50 -> 1250
	Currency string
}

type Expense struct {
	Payer   string
	Amount  Money
	Weights map[string]int
}

// ParseAmount 對應 Python 的 Decimal(text) * 10**exp 再 int()。
// 規格：失敗時回傳 error，不可 panic。
func ParseAmount(text, currency string) (Money, error) {
	exp, ok := Exponent[currency]
	if !ok {
		return Money{}, fmt.Errorf("unknown currency: %s", currency)
	}
	d, ok := new(big.Float).SetString(text)
	if !ok {
		return Money{}, fmt.Errorf("not a number: %q", text)
	}
	scale := new(big.Float).SetInt(new(big.Int).Exp(big.NewInt(10), big.NewInt(int64(exp)), nil))
	scaled := new(big.Float).Mul(d, scale)
	i, _ := scaled.Int(nil) // 向零截斷，對應 Python 的 int()
	return Money{i.Int64(), currency}, nil
}

// ParseLine 解析 "alice paid 12.50 USD for alice,bob*2"。
func ParseLine(line string) (Expense, error) {
	head, tail, _ := strings.Cut(line, " for ") // 對應 str.partition
	f := strings.Fields(head)
	if len(f) != 4 {
		return Expense{}, fmt.Errorf("expected 4 fields before 'for', got %d", len(f))
	}
	payer, verb, amount, currency := f[0], f[1], f[2], f[3]
	if verb != "paid" {
		return Expense{}, fmt.Errorf("expected 'paid', got %q", verb)
	}
	weights := map[string]int{}
	for _, part := range strings.Split(tail, ",") {
		name, w, _ := strings.Cut(part, "*")
		n := 1
		if w != "" {
			var err error
			if n, err = strconv.Atoi(w); err != nil { // 對應 Python 的 int(w)
				return Expense{}, fmt.Errorf("bad weight %q", w)
			}
		}
		weights[name] += n
	}
	m, err := ParseAmount(amount, currency)
	if err != nil {
		return Expense{}, err
	}
	return Expense{payer, m, weights}, nil
}
