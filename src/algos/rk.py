def rabin_karp_search(pattern: str, text: str, prime=101) -> bool:
    m, n = len(pattern), len(text)
    if m > n:
        return False

    d = 256  # number of characters in input alphabet
    h = pow(d, m - 1, prime)
    p = 0  # hash for pattern
    t = 0  # hash for text window

    for i in range(m):
        p = (d * p + ord(pattern[i])) % prime
        t = (d * t + ord(text[i])) % prime

    for s in range(n - m + 1):
        if p == t and text[s:s + m] == pattern:
            return True
        if s < n - m:
            t = (d * (t - ord(text[s]) * h) + ord(text[s + m])) % prime
    return False


def rk_search(textlines: list[str], pattern: str) -> bool:
    text = '\n'.join(textlines)
    return rabin_karp_search(pattern, text)
