package main

import "fmt"

func split(total int, n int) []int {
	shares := make([]int, n)
	for i := range shares {
		shares[i] = total / n
	}
	shares[0] += total % n
	return shares
}

func main() {
	fmt.Println(split(1001, 3), split(-10, 3))
}
