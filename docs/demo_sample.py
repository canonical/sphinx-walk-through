INITIAL_PAIR = (0, 1)


def next_pair(a, b):
    """Return the next pair in the Fibonacci sequence."""
    return b, a + b


def fibonacci(n):
    """Return the first ``n`` Fibonacci numbers."""
    a, b = INITIAL_PAIR
    result = []
    for _ in range(n):
        result.append(a)
        a, b = next_pair(a, b)
    return result
