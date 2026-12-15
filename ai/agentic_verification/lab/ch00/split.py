def split(total: int, n: int) -> list[int]:
    shares = [total // n] * n
    shares[0] += total % n
    return shares


print(split(1001, 3), sum(split(1001, 3)))
print(split(-10, 3), sum(split(-10, 3)))
