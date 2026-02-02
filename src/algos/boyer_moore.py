def boyer_moore_search(lines: list[str], pattern: str) -> bool:
    """
    Return True iff ANY line equals `pattern` exactly (no partial matches).
    - `lines` should be a list of strings, e.g., from file.readlines().
    - Matching is exact; to ignore trailing spaces, change the strip behavior.
    """

    m = len(pattern)

    def bm_equal(line: str) -> bool:
        # Require exact same length
        if len(line) != m:
            return False
        # End-first comparison (BM-style compare)
        j = m - 1
        while j >= 0 and line[j] == pattern[j]:
            j -= 1
        return j < 0

    # Empty-pattern rule: match an empty line only
    if m == 0:
        for raw in lines:
            # line = raw
            if raw == "":
                return True
        return False

    for raw in lines:
        if bm_equal(raw):
            return True
    return False
