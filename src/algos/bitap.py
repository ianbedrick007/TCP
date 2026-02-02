def bitap_search(textlines: list[str], pattern: str) -> bool:
    """
    Implements the Bitap algorithm (also known as the Shift-Or algorithm) to search for an exact pattern
    in a list of text lines.

    Args:
        textlines (list[str]): A list of strings representing the lines of text to search.
        pattern (str): The string pattern to search for.

    Returns:
        bool: True if the pattern is found in any of the text lines, False otherwise.
    """
    m = len(pattern)  # Length of the pattern
    if m == 0:
        # An empty pattern should only match a line that is also empty.
        return "" in textlines
    mask: dict = {}  # Dictionary to store bit masks for each character in the pattern

    # Build the bit mask for the pattern
    for i, c in enumerate(pattern):
        mask[c] = mask.get(c, 0) | (1 << i)

    # Iterate through each line in the text
    for line in textlines:
        line = line.strip()  # Remove leading/trailing whitespace
        if len(line) != m:  # Skip lines that do not match the pattern length
            continue

        state = 0  # Initialize the state for the current line

        # Process each character in the line
        for c in line:
            state = ((state << 1) | 1) & mask.get(c, 0)  # Update the state based on the character

        # Check if the final state indicates a match
        if state & (1 << (m - 1)):
            return True

    return False  # Return False if no match is found
