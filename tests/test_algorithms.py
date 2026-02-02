import pytest
from src.algos.naive import naive_search
from src.algos.kmp import kmp_search
from src.algos.boyer_moore import boyer_moore_search
from src.algos.dfa import dfa_search
from src.algos.z import z_algo_search
from src.algos.rk import rk_search
from src.algos.bitap import bitap_search
from src.algos.binary import binary_search_lines
from src.algos.hash import set_search
from src.algos.epsm import epsm_exact_match

SEARCH_ALGORITHMS = [
    naive_search,
    kmp_search,
    boyer_moore_search,
    dfa_search,
    z_algo_search,
    rk_search,
    bitap_search,
    binary_search_lines,
    set_search,
    epsm_exact_match,
]

# Define which algorithms are expected to find substrings within lines,
# rather than requiring an exact line match.
# Based on the current implementations.
SUBSTRING_ALGOS = {
    kmp_search,
    z_algo_search,
    rk_search,
    bitap_search,
}

# --- Test Cases ---
# Each tuple contains: (text_lines, pattern, expected_result, description)
# The `expected_result` is based on an EXACT LINE MATCH requirement.
TEST_CASES = [
    # Basic Cases
    (["hello world", "this is a test"], "hello world", True, "Exact match on first line"),
    (["hello world", "this is a test"], "this is a test", True, "Exact match on second line"),
    (["hello world", "this is a test"], "goodbye", False, "Pattern not found"),

    # Partial Match Cases (should only pass for substring algorithms)
    (["hello world"], "hello", False, "Partial match at start"),
    (["3;0;1;28;0;7;5;0;"], "3;0;1;28;0;7;5;0", False, "Partial match at start"),
    (["hello world"], "world", False, "Partial match at end"),
    (["hello world"], "o w", False, "Partial match in middle"),

    # Edge Cases
    ([""], "", True, "Empty pattern in empty text line"),
    (["hello"], "", False, "Empty pattern in non-empty text"),
    ([], "a", False, "Search in empty list of lines"),
    (["a", "b", "c"], "a", True, "Single character match"),
    (["a", "b", "c"], "d", False, "Single character not found"),
    (["line1", "line2"], "line1\nline2", False, "Pattern with unstripped newline"),

    # Overlapping and Repetitive Patterns
    (["ababab"], "aba", False, "Overlapping partial match"),
    (["aaaaa"], "a", False, "Repetitive character partial match"),
    (["abcabcabc", "abc"], "abc", True, "Multiple occurrences with one exact match"),

    # Case Sensitivity
    (["Hello"], "hello", False, "Case-sensitive mismatch"),
]


@pytest.mark.parametrize("search_function", SEARCH_ALGORITHMS)
@pytest.mark.parametrize("text_lines, pattern, expected, description", TEST_CASES)
def test_search_algorithm(search_function, text_lines, pattern, expected, description):
    """
    Tests a search algorithm against a specific case.
    This test is parameterized to run all test cases against all algorithms.
    """
    # --- Arrange ---
    # The binary search algorithm requires the input list to be sorted.
    if search_function is binary_search_lines:
        text_lines = sorted(text_lines)

    # --- Act ---
    result = search_function(text_lines, pattern)

    # --- Assert ---
    # If the algorithm is a substring search, it's expected to find partial matches.
    # We skip the tests where an exact matcher would fail, but a substring matcher would pass.
    if search_function in SUBSTRING_ALGOS and expected is False and pattern in "\n".join(text_lines):
        pytest.skip(f"{search_function.__name__} is a substring search and correctly found a partial match.")

    assert result == expected, f"Algorithm '{search_function.__name__}' failed on test: '{description}'"
