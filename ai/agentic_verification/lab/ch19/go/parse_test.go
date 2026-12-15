package tabsplit

import (
	"os"
	"strings"
	"testing"
)

// 範例測試：對應 Python 版的 test_parse.py，兩個都會過。
func TestParseBasic(t *testing.T) {
	e, err := ParseLine("alice paid 12.50 USD for alice,bob,carol")
	if err != nil || e.Amount != (Money{1250, "USD"}) || len(e.Weights) != 3 {
		t.Fatalf("got %+v, %v", e, err)
	}
}

func TestParseWeights(t *testing.T) {
	e, err := ParseLine("bob paid 3000 JPY for alice*2,bob")
	if err != nil || e.Weights["alice"] != 2 || e.Weights["bob"] != 1 {
		t.Fatalf("got %+v, %v", e, err)
	}
}

// FuzzParseAmount：預言只有一條——「不准 panic」。回傳 error 是允許的失敗方式。
func FuzzParseAmount(f *testing.F) {
	f.Add("12.50", "USD")
	f.Add("3000", "JPY")
	f.Fuzz(func(t *testing.T, text, currency string) {
		ParseAmount(text, currency) // panic 會被 fuzz 引擎當成失敗
	})
}

// FuzzParseLine：不准 panic，而且解析成功時每個參與者名字非空、前後沒有空白。
// FUZZ_IGNORE=empty-name,whitespace：已知問題先放過，讓 fuzz 繼續找別的（fuzz 遇到第一個失敗就停）。
func FuzzParseLine(f *testing.F) {
	ignore := os.Getenv("FUZZ_IGNORE")
	ignoreEmpty := strings.Contains(ignore, "empty-name")
	ignoreSpace := strings.Contains(ignore, "whitespace")
	f.Add("alice paid 12.50 USD for alice,bob,carol")
	f.Add("bob paid 3000 JPY for alice*2,bob")
	f.Fuzz(func(t *testing.T, line string) {
		e, err := ParseLine(line)
		if err != nil {
			return
		}
		for name := range e.Weights {
			if name == "" && ignoreEmpty {
				continue
			}
			if name == "" {
				t.Fatalf("empty participant name in %q", line)
			}
			if name != strings.TrimSpace(name) && !ignoreSpace {
				t.Fatalf("participant %q has surrounding whitespace in %q", name, line)
			}
		}
	})
}
