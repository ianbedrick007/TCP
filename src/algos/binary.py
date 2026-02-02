import bisect


def binary_search_lines(textlines: list[str], pattern: str) -> bool:
    """
        Performs a binary search on a list of text lines to determine if a given pattern exists.

        The function first strips and sorts the input lines, then uses the `bisect` module to
        perform a binary search for the specified pattern.

        Args:
            textlines (list[str]): A list of strings representing the lines of text to search.
            pattern (str): The string pattern to search for in the sorted list of lines.

        Returns:
            bool: True if the pattern is found in the list, False otherwise.
    """
    sorted_lines = sorted(line.strip() for line in textlines)  # Strip whitespace and sort the lines
    i = bisect.bisect_left(sorted_lines, pattern)  # Find the insertion point for the pattern
    return i < len(sorted_lines) and sorted_lines[i] == pattern  # Check if the pattern exists at the found index
