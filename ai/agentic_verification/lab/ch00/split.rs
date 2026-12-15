fn split(total: i64, n: usize) -> Vec<i64> {
    let mut shares = vec![total / n as i64; n];
    shares[0] += total % n as i64;
    shares
}

fn main() {
    let s = split(1001, 3);
    println!("{:?} sum={}", s, s.iter().sum::<i64>());
    println!("{:?}", split(-10, 3));
}
