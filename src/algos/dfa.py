from functools import lru_cache


class FSAMatcher:
    """
    Finite-State Automaton (deterministic) for substring search.
    - States: m where m = len(pattern); state q means we've matched pattern[:q]
    - Accepting state: m
    - Transition δ(q, a) computed lazily using the pattern's prefix function (LPS)
    - New: boundary-checked matching so partial line matches are rejected.
    """

    def __init__(self, pattern: str):
        self.pattern = pattern
        self.m = len(pattern)
        self.lps = self._compute_lps(pattern)

    @staticmethod
    def _compute_lps(p: str):
        """Standard KMP prefix-function (the longest proper prefix that is also suffix)."""
        m = len(p)
        lps = [0] * m
        k = 0
        for i in range(1, m):
            while k > 0 and p[i] != p[k]:
                k = lps[k - 1]
            if p[i] == p[k]:
                k += 1
                lps[i] = k
        return lps

    @lru_cache(maxsize=None)
    def _delta(self, q: int, a: str) -> int:
        """
        Lazy transition δ(q, a):
        - If next char matches, advance.
        - Otherwise, follow failure links (via lps) until we can match or fall to 0.
        """
        if q < self.m and a == self.pattern[q]:
            return q + 1
        while q > 0:
            q = self.lps[q - 1]
            if a == self.pattern[q]:
                return q + 1
        return 1 if self.m > 0 and a == self.pattern[0] else 0

    @staticmethod
    def _is_line_boundary_match(text: str, start: int, end: int) -> bool:
        """
        Check that [start, end] (inclusive) covers exactly one full line:
        - start is at beginning or preceded by '\n'
        - end is at last char or followed by '\n'
        """
        left_ok = (start == 0) or (text[start - 1] == '\n')
        right_ok = (end == len(text) - 1) or (text[end + 1] == '\n')
        return left_ok and right_ok

    def contains(self, text: str, *, full_line_only: bool = False) -> bool:
        """Return True if the pattern occurs in text. If full_line_only=True, reject partial line matches."""
        if self.m == 0:
            return True
        # If full-line is requested and the pattern itself contains a newline, it can't match a single line.
        if full_line_only and '\n' in self.pattern:
            return False

        q = 0
        for i, ch in enumerate(text):
            q = self._delta(q, ch)
            if q == self.m:
                start = i - self.m + 1
                if not full_line_only or self._is_line_boundary_match(text, start, i):
                    return True
                # Reject this match but continue searching (KMP-style overlap)
                q = self.lps[self.m - 1]
        return False


def dfa_search(textlines: list[str], pattern: str) -> bool:
    if not pattern:
        return "" in textlines

    text = '\n'.join(textlines)
    return FSAMatcher(pattern).contains(text, full_line_only=True)
