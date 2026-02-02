"""
    Benchmarks and compares the performance of various string-searching algorithms.

    This script measures the execution time of algorithms on generated text files of
    different sizes. It aggregates the results, prints a summary table to the console,
    and generates plots to visualize the performance comparison. The behavior
    (preloading vs. re-reading the file) is controlled by the 'reread_on_query'
    setting in the main configuration file.
"""

import os
import sys
import time
from typing import List

import matplotlib.pyplot as plt
import pandas as pd
from pandas import DataFrame

from src.algos.binary import binary_search_lines
from src.algos.bitap import bitap_search
from src.algos.boyer_moore import boyer_moore_search
from src.algos.dfa import dfa_search
from src.algos.epsm import epsm_exact_match
from src.algos.hash import set_search
from src.algos.kmp import kmp_search
from src.algos.naive import naive_search
from src.algos.rk import rk_search
from src.algos.z import z_algo_search
from src.config import load_config
from src.server import load_file

pd.set_option('display.max_columns', None)
pd.set_option('display.width', None)

CONFIG = load_config()

benchmark_dir = "/var/docs" if sys.platform.startswith("linux") else os.path.join(os.path.dirname(__file__), "..",
                                                                                  "docs")
# Create logging directory if it does not exist
if not os.path.exists(benchmark_dir):
    os.makedirs(benchmark_dir)
benchmark_file_path = os.path.abspath(os.path.join(benchmark_dir, ""))


def benchmark(file_path: str, queries: List[str], sizes: List[int]) -> DataFrame:
    """
        Benchmarks the performance of various string search algorithms on files of different sizes.

    Args:
        file_path (str): The path to which the test files will be written.
        queries (List[str]): A list of query strings to search for in the file.
        sizes (List[int]): A list of file sizes (number of lines) to test.

    Returns:
        DataFrame: A pandas DataFrame containing the benchmark results with columns:
                   - "Size": The size of the file (number of lines).
                   - "Method": The name of the search algorithm.
                   - "Query": The query string used.
                   - "Time (ms)": The time taken by the algorithm in milliseconds.
        Png file: benchmark graph in png format.
    """
    columns = ["Size", "Method", "Query", "Time (ms)"]
    if not sizes or not queries:
        return pd.DataFrame(columns=columns)

    results: list = []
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
    # --- Benchmarking Strategy ---
    # 1. Iterate through each specified file size.
    # 3. Based on the REREAD_ON_QUERY config, either preload the file or prepare to read it repeatedly.
    # 4. Iterate through each search algorithm and each query string.
    # 5. Time the execution of each search and store the result
    # For each size, generate a temporary test file.
    for size in sizes:
        with open(file_path, 'w') as f:
            for i in range(size):
                f.write(f"string{i}\n")
    # Based on the REREAD_ON_QUERY config, either preload the file or prepare to read it repeatedly.
        if not CONFIG['reread_on_query']:
            try:
                preloaded_lines = load_file(file_path)
                for name, func in methods:
                    for query in queries:
                        start_time = time.time()
                        func(preloaded_lines, query)
                        end_time = time.time()
                        elapsed = (end_time - start_time) * 1000
                        results.append({"Size": size, "Method": name, "Query": query, "Time (ms)": elapsed})
            except Exception as e:
                print(f"Error with size {size}: {e}")
                continue
        else:
            for name, func in methods:
                for query in queries:
                    try:
                        start_time = time.time()
                        with open(file_path, 'r') as f:
                            lines = f.readlines()
                        func(lines, query)
                        end_time = time.time()
                        elapsed = (end_time - start_time) * 1000
                        results.append({"Size": size, "Method": name, "Query": query, "Time (ms)": elapsed})
                    except Exception as e:
                        print(f"Error with size {size}, query {query}: {e}")
                        continue

    return pd.DataFrame(results, columns=columns)


def generate_benchmark_report(df: DataFrame):
    """
    Generates and saves a plot from the benchmark results DataFrame.

    The plot's title and filename depend on the REREAD_ON_QUERY config setting.

    Args:
        df: The DataFrame containing aggregated benchmark results.
    """
    if not CONFIG['reread_on_query']:
        for method in df["Method"].unique():
            subset = df[df["Method"] == method]
            plt.plot(subset["Size"], subset["Time (ms)"], label=method)
        plt.title("REREAD_ON_QUERY = False")
        plt.xlabel("File Size (Lines)")
        plt.ylabel("Time per Query (ms)")
        plt.legend()
        plt.savefig(
            os.path.abspath(os.path.join(benchmark_dir, "preload_performance_chart.png")))
    else:
        for method in df["Method"].unique():
            subset = df[df["Method"] == method]
            plt.plot(subset["Size"], subset["Time (ms)"], label=method)
        plt.title("REREAD_ON_QUERY = True")
        plt.xlabel("File Size (Lines)")
        plt.ylabel("Time per Query (ms)")
        plt.legend()
        plt.savefig(os.path.abspath(os.path.join(benchmark_dir, "reread_performance_chart.png")))

    plt.close()


def main():
    """Main function to run the full benchmark and generate the report."""
    search_strings = ["String"]
    file_sizes = [10000, 50000, 100000, 250000, 1000000]

    df_raw = benchmark("data/benchmark_test.txt", search_strings, sizes=file_sizes)

    df_agg = df_raw.groupby(["Size", "Method"], as_index=False).agg({"Time (ms)": 'mean'})
    print("--- Benchmark Results (Mean Time in ms) ---")
    print(df_agg.pivot(index="Size", columns="Method", values="Time (ms)"))

    generate_benchmark_report(df_agg)
    print(f"\nBenchmark chart saved in '{benchmark_dir}' directory.")


if __name__ == "__main__":
    main()
