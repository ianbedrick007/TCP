def set_search(textlines: list[str], pattern: str) -> bool:
    """
    Checks if a given pattern exists in a list of text lines.

    Args:
        textlines (list[str]): A list of strings representing the lines of text to search.
        pattern (str): The string pattern to search for.

    Returns:
        bool: True if the pattern is found in the text lines, False otherwise.
    """
    return pattern in set(line.strip() for line in textlines)