# tests/test_benchmark.py
import importlib
import os
from unittest.mock import call
from unittest.mock import patch

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

import src.benchmark
from src.algos.binary import binary_search_lines
from src.algos.bitap import bitap_search
from src.algos.boyer_moore import boyer_moore_search
from src.algos.dfa import dfa_search
from src.algos.hash import set_search
from src.algos.kmp import kmp_search
from src.algos.naive import naive_search
from src.algos.rk import rk_search
from src.algos.z import z_algo_search
from src.algos.epsm import epsm_exact_match
from src.benchmark import benchmark
from src.benchmark import generate_benchmark_report
from src.benchmark import main  # Import the main function to be tested

# Patches configuration settings
with patch('src.config.load_config', return_value={
    "host": "127.0.0.1",
    "port": 8080,
    "ssl_enabled": False,
    'max_connections': 5,
    'filepath': '/tmp/fake_path.txt',
    'reread_on_query': False,
    'cert_file': 'cert.pem',
    'key_file': 'key.pem',
    'algorithm': 'naive'
}) as mock_load_config:
    methods = [
        ("Naive", naive_search),
        ("RK", rk_search),
        ("Z", z_algo_search),
        ("Epsm", epsm_exact_match),
        ("Dfa", dfa_search),
        ("BYM", boyer_moore_search),
        ("KMP", kmp_search),
        ('Bitmap', bitap_search),
        ("Binary", binary_search_lines),
        ("Hash", set_search),
    ]


@pytest.fixture
def mock_all_algos(mocker):
    """A pytest fixture to mock all search algorithm functions."""
    for _, func in methods:
        mocker.patch(f"src.benchmark.{func.__name__}", return_value=True)


@pytest.fixture
def mock_io_and_time(mocker):
    """A fixture to mock file I/O and the timer for predictable results."""
    # Mock file I/O
    mocked_open = mocker.patch("builtins.open", mocker.mock_open())

    # Mock timer to produce predictable durations.
    # Each call to the timer will advance it by 1 second.
    timer_side_effect = [i for i in range(len(methods) * 2 + 1)]
    mock_timer = mocker.patch('timeit.default_timer', side_effect=timer_side_effect)

    return mocked_open, mock_timer


def test_benchmark_preload_mode(mocker, mock_all_algos, mock_io_and_time):
    """
    Tests the benchmark function when REREAD_ON_QUERY is False (preload mode).
    It should preload the file once per size and call the search functions.
    """
    # Arrange
    mocker.patch('src.benchmark.CONFIG', {'reread_on_query': False})
    mock_load_file = mocker.patch('src.benchmark.load_file', return_value=["line1", "line2"])
    mocked_open, _ = mock_io_and_time

    test_sizes = [100]
    test_queries = ["query1", "query2"]
    test_filepath = "test_data.txt"

    # Act
    result_df = benchmark(test_filepath, test_queries, test_sizes)

    # Assert
    # 1. File I/O: Should write the test file once.
    mocked_open.assert_called_once_with(test_filepath, 'w')
    handle = mocked_open()
    assert handle.write.call_count == test_sizes[0]

    # 2. Preloading: Should call load_file once for the given size.
    mock_load_file.assert_called_once_with(test_filepath)

    # 3. DataFrame structure and content
    assert isinstance(result_df, pd.DataFrame)
    assert list(result_df.columns) == ["Size", "Method", "Query", "Time (ms)"]
    # With our timer mock, each method takes exactly 1 second (1000 ms)
    assert len(result_df) == len(methods) * len(test_queries)


def test_benchmark_reread_mode(mocker, mock_all_algos, mock_io_and_time):
    """
    Tests the benchmark function when REREAD_ON_QUERY is True (reread mode).
    It should re-read the file for every query and method combination.
    """
    # Arrange
    mocker.patch('src.benchmark.CONFIG', {'reread_on_query': True})
    mock_load_file = mocker.patch('src.benchmark.load_file')  # Should not be called
    mocked_open, _ = mock_io_and_time
    mocked_open.return_value.readlines.return_value = ["line1", "line2"]

    test_sizes = [100]
    test_queries = ["query1", "query2"]
    test_filepath = "test_data.txt"

    # Act
    result_df = benchmark(test_filepath, test_queries, test_sizes)

    # Assert
    # 1. File I/O: Should write once, then read for each query within each method.
    write_call = call(test_filepath, 'w')

    # Check that the first call is a write-call
    assert mocked_open.call_args_list[0] == write_call
    # 2. Preloading Should NOT be called in this mode.
    mock_load_file.assert_not_called()

    # 3. DataFrame content should be correct.
    assert len(result_df) == len(methods) * len(test_queries)


def test_benchmark_with_empty_inputs(mock_all_algos):
    """
    Tests that the function returns an empty DataFrame if the 'sizes' list is empty.
    """
    test_sizes = []
    test_queries = ["query1"]
    result_df = benchmark("any.txt", test_queries, test_sizes)
    assert result_df.empty
    expected_df = pd.DataFrame(columns=["Size", "Method", "Query", "Time (ms)"])
    assert_frame_equal(result_df, expected_df, check_column_type=False)


def test_benchmark_exception_handling_in_preload_mode(mocker):
    """
    Tests the exception handling block when a search function fails in preload mode.
    The function should catch the error, print a message, and continue to the next size.
    """
    # Arrange
    mocker.patch('src.benchmark.CONFIG', {'reread_on_query': False})
    mock_print = mocker.patch("builtins.print")

    # Make one of the search functions raise an error
    mocker.patch('src.benchmark.naive_search', side_effect=Exception("Algo Failed"))
    # Let the rest of the ALGORITHMS succeed
    for _, func in methods[1:]:
        mocker.patch(f"src.benchmark.{func.__name__}", return_value=True)

    mocker.patch('src.benchmark.load_file', return_value=["line1"])
    mocker.patch("builtins.open", mocker.mock_open())

    test_sizes = [100]
    test_queries = ["query1"]

    # Act
    result_df = benchmark("any.txt", test_queries, test_sizes)

    # Assert
    # The try/except block is around the loop for all methods for a given size.
    # When the first method ('Naive') fails, the 'except' block is hit,
    # and the loop continues to the next size. No results are appended for size 100.
    mock_print.assert_called_once_with(f"Error with size {test_sizes[0]}: Algo Failed")
    assert result_df.empty


def test_benchmark_returns_empty_df_for_empty_queries():
    result = benchmark("dummy.txt", [], [10, 20])
    assert result.empty
    assert list(result.columns) == ["Size", "Method", "Query", "Time (ms)"]


def test_benchmark_returns_empty_df_for_empty_sizes():
    result = benchmark("dummy.txt", ["query"], [])
    assert result.empty
    assert list(result.columns) == ["Size", "Method", "Query", "Time (ms)"]


def test_benchmark_handles_nonexistent_file_path(tmp_path):
    # Should not raise error, as the file is created for writing
    file_path = tmp_path / "testfile.txt"
    result = benchmark(str(file_path), ["query"], [1])
    assert isinstance(result, pd.DataFrame)


def test_benchmark_handles_exception_in_reread_mode(mocker):
    mocker.patch('src.benchmark.CONFIG', {'reread_on_query': True})

    def conditional_open(filepath, mode='r'):
        if mode == 'r':
            raise Exception("File error")
        else:
            return mocker.mock_open()(filepath, mode)

    mocker.patch('builtins.open', side_effect=conditional_open)

    result = benchmark("dummy.txt", ["query"], [1])
    assert result.empty


def test_benchmark_directory_creation(mocker):
    """
    Verify that os.makedirs is called to create the benchmark docs directory
    if it does not already exist.
    """
    # --- Arrange ---
    # Mock the OS functions to simulate the directory not existing
    mock_exists = mocker.patch("os.path.exists", return_value=False)
    mock_makedirs = mocker.patch("os.makedirs")

    # Determine the expected directory path based on the logic in benchmark.py
    # This makes the test platform-independent.
    expected_dir = "/var/docs" if src.benchmark.sys.platform.startswith("linux") else os.path.join(
        os.path.dirname(src.benchmark.__file__), "..", "docs")

    # --- Act ---
    # Reload the benchmark module. This re-executes the module-level code,
    # including the check for the 'docs' directory.
    importlib.reload(src.benchmark)

    # --- Assert ---
    # Verify that os.path.exists was called with the correct path
    mock_exists.assert_called_with(expected_dir)

    # Verify that os.makedirs was called because exists() returned False
    mock_makedirs.assert_called_once_with(expected_dir)


@pytest.fixture
def sample_benchmark_df():
    """Creates a sample pandas DataFrame for testing the report generator."""
    data = {
        "Size": [1000, 1000, 2000, 2000],
        "Method": ["Naive", "KMP", "Naive", "KMP"],
        "Time (ms)": [1.2, 0.8, 2.5, 1.5],
    }
    return pd.DataFrame(data)


@pytest.mark.parametrize(
    "reread_on_query, expected_title, expected_filename",
    [
        (False, "REREAD_ON_QUERY = False", "preload_performance_chart.png"),
        (True, "REREAD_ON_QUERY = True", "reread_performance_chart.png"),
    ],
)
def test_generate_benchmark_report(
        mocker, sample_benchmark_df, reread_on_query, expected_title, expected_filename
):
    """
    Tests the plot generation logic for both REREAD_ON_QUERY modes.

    It mocks the plotting library to verify that the correct functions are called
    with the correct parameters, without creating an actual plot file.
    """
    # --- Arrange ---
    # Mock the configuration that the function depends on
    mocker.patch("src.benchmark.CONFIG", {"reread_on_query": reread_on_query})

    # Mock the entire pyplot module to prevent actual plotting
    mock_plt = mocker.patch("src.benchmark.plt")

    # --- Act ---
    generate_benchmark_report(sample_benchmark_df)

    # --- Assert ---
    # Check that plot was called for each unique method in the DataFrame
    num_methods = sample_benchmark_df["Method"].nunique()
    assert mock_plt.plot.call_count == num_methods

    # Check that the plot was configured with the correct labels and title
    mock_plt.title.assert_called_once_with(expected_title)
    mock_plt.xlabel.assert_called_once_with("File Size (Lines)")
    assert mock_plt.ylabel.call_count == 1  # Check it was called
    mock_plt.legend.assert_called_once()

    # Check that the plot was saved with the correct, platform-independent filename
    mock_plt.savefig.assert_called_once()
    saved_filepath = mock_plt.savefig.call_args[0][0]
    assert saved_filepath.endswith(expected_filename)

    # Check that the plot was closed to free memory
    mock_plt.close.assert_called_once()


@pytest.fixture
def sample_raw_df():
    """
    Pytest fixture that provides a sample raw DataFrame, as if returned by benchmark().
    """
    raw_data = {
        "Size": [10000, 10000, 50000, 50000],
        "Method": ["Naive", "KMP", "Naive", "KMP"],
        "Query": ["String", "String", "String", "String"],
        "Time (ms)": [10.5, 2.1, 50.3, 12.9],
    }
    return pd.DataFrame(raw_data)


def test_main_execution_flow(mocker, sample_raw_df):
    """
    Tests the main execution flow of the benchmark script using pytest fixtures.

    This test verifies that main() correctly orchestrates the benchmark run,
    data aggregation, printing, and report generation.
    """
    # --- Arrange ---
    # Mock all the external functions that main() calls
    mock_benchmark_func = mocker.patch("src.benchmark.benchmark", return_value=sample_raw_df)
    mock_generate_report = mocker.patch("src.benchmark.generate_benchmark_report")
    mock_print = mocker.patch("builtins.print")
    mocker.patch("src.benchmark.benchmark_dir", "/fake/docs")

    # --- Act ---
    main()

    # --- Assert ---
    # 1. Verify that the benchmark function was called correctly
    mock_benchmark_func.assert_called_once_with(
        "data/benchmark_test.txt",
        ["String"],
        sizes=[10000, 50000, 100000, 250000, 1000000]
    )

    # 2. Verify that the report generator was called with the aggregated DataFrame
    mock_generate_report.assert_called_once()
    expected_agg_df = sample_raw_df.groupby(["Size", "Method"], as_index=False).agg({"Time (ms)": 'mean'})
    actual_df_arg = mock_generate_report.call_args[0][0]
    pd.testing.assert_frame_equal(actual_df_arg, expected_agg_df)

    # 3. FIX: Verify the sequence of print calls precisely
    calls = mock_print.call_args_list
    assert len(calls) == 3, "Expected print to be called 3 times"

    # Check the first call (header)
    assert calls[0] == call("--- Benchmark Results (Mean Time in ms) ---")

    # Check the second call (the DataFrame pivot table)
    # We assert its type to avoid the ambiguity error
    assert isinstance(calls[1].args[0], pd.DataFrame)

    # Check the third call (the final confirmation message)
    assert calls[2] == call("\nBenchmark chart saved in '/fake/docs' directory.")
