def compute_lps(pattern):
    """
    Compute the Longest Prefix Suffix (LPS) array for KMP.
    lps[i] = length of the longest proper prefix of pattern[:i+1]
             which is also a suffix of pattern[:i+1].
    """
    lps = [0] * len(pattern)
    length = 0  # length of the previous longest prefix suffix
    i = 1

    while i < len(pattern):
        if pattern[i] == pattern[length]:
            length += 1
            lps[i] = length
            i += 1
        else:
            if length != 0:
                length = lps[length - 1]
            else:
                lps[i] = 0
                i += 1
    return lps


def kmp_search(textlines, pattern):
    """
    KMP search for occurrences of 'pattern' in 'text'.
    Returns a list of starting indices where pattern is found.
    """
    text = '\n'.join(textlines)
    if not pattern:
        return True
    if len(pattern) > len(text):
        return False

    lps = compute_lps(pattern)
    result = []

    i = j = 0  # i -> text index, j -> pattern index

    while i < len(text):
        if pattern[j] == text[i]:
            i += 1
            j += 1

        if j == len(pattern):
            result.append(i - j)  # match found
            j = lps[j - 1]  # continue search

        elif i < len(text) and pattern[j] != text[i]:
            if j != 0:
                j = lps[j - 1]
            else:
                i += 1

    return len(result) > 0