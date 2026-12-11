from itertools import product


def count(a, x):
    i = c = 0
    while i < len(a):
        if a[i] == x:
            c += 1
        i += 1
    return c


def minimum(a):
    m, i = a[0], 1
    while i < len(a):
        if a[i] < m:
            m = a[i]
        i += 1
    return m


def copy_pos(a, b):
    i = j = 0
    while i < len(a):
        if a[i] > 0:
            b[j] = a[i]
            j += 1
        i += 1
    return j


def max3(x, y, z):
    m = x
    if y > m:
        m = y
    if z > m:
        m = z
    return m


def check(ok):
    if not ok:
        raise AssertionError("example disagrees with specification")


if __name__ == '__main__':
    cases = dict(count=0, minimum=0, copy_pos=0, max3=0)
    domain = range(-2, 3)
    for n in range(6):
        for a in product(domain, repeat=n):
            for x in domain:
                check(count(a, x) == a.count(x))
                cases['count'] += 1
            if a:
                check(minimum(a) == min(a))
                cases['minimum'] += 1
            expected = [v for v in a if v > 0]
            for capacity in (n, n + 2):
                b = [None] * capacity
                j = copy_pos(a, b)
                check(j == len(expected) and b[:j] == expected and b[j:] == [None] * (capacity-j))
                cases['copy_pos'] += 1
    for args in product(domain, repeat=3):
        check(max3(*args) == max(args))
        cases['max3'] += 1
    for name, number in cases.items():
        print(f'{name}: {number} passed')
    print(f'Total: {sum(cases.values())} passed (finite examples, not a proof)')
