def epsm_exact_match(textlines:list[str], pattern: str) -> bool:
    """
    Simulated EPSM-style exact match in pure Python.
    Returns True if `pattern` exactly matches any line in `textlines`.
    """
    # Pre-check: length of pattern
    pat_len = len(pattern)

    for line in textlines:
        # Strip newline characters for exact match
        candidate = line.rstrip("\r\n")

        # Quick length check (EPSM would skip on mismatch)
        if len(candidate) != pat_len:
            continue

        # Compare in fixed-size chunks (simulate "packed" compare)
        match = True
        for i in range(0, pat_len, 8):  # 8-char "word" chunks
            if candidate[i:i+8] != pattern[i:i+8]:
                match = False
                break

        if match:
            return True

    return False