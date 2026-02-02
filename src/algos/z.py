def z_array(s: str) -> list[int]:
    z = [0] * len(s)
    l, r = 0, 0
    for i in range(1, len(s)):
        if i <= r:
            z[i] = min(r - i + 1, z[i - l])
        while i + z[i] < len(s) and s[z[i]] == s[i + z[i]]:
            z[i] += 1
        if i + z[i] - 1 > r:
            l, r = i, i + z[i] - 1
    return z


def z_search(pattern: str, text: str) -> bool:
    combined = pattern + "$" + text
    z = z_array(combined)
    m = len(pattern)
    return any(i == m for i in z)


def z_algo_search(textlines: list[str], pattern: str) -> bool:
    return any(z_search(pattern, line) for line in textlines)
