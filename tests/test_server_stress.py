import os
import socket
from unittest.mock import patch, MagicMock
import pytest
from src import server_stress


@pytest.fixture(autouse=True)
def isolate_tests(monkeypatch, tmp_path):
    """
    Fixture to isolate tests from the file system and global state.
    It mocks config loading and redirects file/log output to a temporary directory.
    """
    # Redirect the config file to a temporary path
    temp_config_path = tmp_path / "config.ini"
    monkeypatch.setattr(server_stress, "CONFIG_FILE", str(temp_config_path))

    # Redirect the log file to a temporary path
    temp_log_path = tmp_path / "stress_server.log"
    monkeypatch.setattr(server_stress, "log_file_path", str(temp_log_path))

    # Redirect results CSV to a temporary path
    temp_results_path = tmp_path / "results.csv"
    monkeypatch.setattr(server_stress, "results_file_csv", str(temp_results_path))

    # Mock config loading to prevent file-not-found on startup
    monkeypatch.setattr(server_stress, "BASE_CONFIG", {
        "filepath": "/fake/path",
        "reread_on_query": False,
        "algorithm": "hash",
        "max_connections": 100
    })


def test_temporary_file_creation(tmp_path):
    """
    Tests if `temporary_file` creates a file with the correct content and size.
    """
    # The function creates a ./tmp dir, let's point it to our test dir
    test_tmp_dir = tmp_path / "tmp"
    test_tmp_dir.mkdir()  # Create the directory so open() can succeed
    with patch.object(server_stress.os, "makedirs"), \
            patch.object(server_stress.tempfile, "NamedTemporaryFile",
                         lambda mode, suffix, delete, dir: open(test_tmp_dir / "test.txt", mode)):
        file_path = server_stress.temporary_file(100)

        assert os.path.basename(file_path) == "test.txt"
        with open(file_path, "r") as f:
            lines = f.readlines()
        assert len(lines) == 100
        assert "existing_string\n" in lines
        assert "string0\n" in lines


def test_update_config(tmp_path):
    """
    Tests if `update_config` writes the correct settings to the config file.
    """
    config_path = tmp_path / "config.ini"
    file_path = "/test/path/data.txt"

    # We need to patch the CONFIG_FILE constant used by the function
    with patch.object(server_stress, "CONFIG_FILE", str(config_path)), \
            patch("src.server_stress.os.path.exists", return_value=True):
        server_stress.update_config(reread_on_query=True, file_path=file_path)

        with open(config_path, "r") as f:
            content = f.read()

        assert "[SETTINGS]" in content
        assert "REREAD_ON_QUERY = true" in content
        assert f"LINUXPATH = {file_path}" in content
        assert "algorithm = hash" in content  # This one is correct as is


def test_create_client_query_success():
    """
    Tests `create_client_query` for a successful request/response cycle.
    """
    with patch("src.server_stress.socket.socket") as mock_socket_class, \
            patch("src.server_stress.time.time", side_effect=[1.0, 2.5]):
        mock_sock_instance = MagicMock()
        mock_sock_instance.recv.return_value = b"STRING EXISTS\n"
        mock_socket_class.return_value.__enter__.return_value = mock_sock_instance

        result = server_stress.create_client_query("test", "existing")

        mock_sock_instance.connect.assert_called_once_with(("localhost", 8080))
        mock_sock_instance.sendall.assert_called_once_with(b"test")
        assert result["response"] == "STRING EXISTS"
        assert result["error"] is None
        assert result["duration_ms"] > 0


def test_create_client_query_failure():
    """
    Tests `create_client_query` for a connection failure.
    """
    with patch("src.server_stress.socket.socket") as mock_socket_class:
        mock_sock_instance = MagicMock()
        mock_sock_instance.connect.side_effect = socket.timeout("Connection timed out")
        mock_socket_class.return_value.__enter__.return_value = mock_sock_instance

        result = server_stress.create_client_query("test", "existing")

        assert result["response"] is None
        assert "Connection timed out" in result["error"]


@patch("src.server_stress.create_client_query")
def test_simulate_qps(mock_create_client_query):
    """
    Tests if `simulate_qps` calls the client query function at the correct rate.
    """
    # Make the mock return a valid result structure
    mock_create_client_query.return_value = {"error": None}

    qps = 50
    duration = 0.2  # Short duration for a fast test
    expected_calls = int(qps * duration)

    server_stress.simulate_qps(qps, duration, ["existing"])

    # The number of calls should be close to the expected number
    assert mock_create_client_query.call_count == pytest.approx(expected_calls, abs=1)


@patch("src.server_stress.socket.create_connection")
def test_is_server_up(mock_create_connection):
    """
    Tests `is_server_up` for both up and down states.
    """
    # Case 1: Server is up
    mock_create_connection.return_value.__enter__.return_value = True
    assert server_stress.is_server_up() is True
    mock_create_connection.assert_called_with(("localhost", 8080), timeout=2)

    # Case 2: Server is down
    mock_create_connection.side_effect = socket.error
    assert server_stress.is_server_up() is False
    # It should try 5 times
    assert mock_create_connection.call_count == 1 + 5


@patch("src.server_stress.subprocess.run")
def test_stop_server(mock_subprocess_run):
    """
    Tests if `stop_server` calls the correct process killing command.
    """
    server_stress.stop_server()
    mock_subprocess_run.assert_called_once_with(["pkill", "-f", "server.py"], check=False)


@patch("src.server_stress.temporary_file")
@patch("src.server_stress.update_config")
@patch("src.server_stress.threading.Thread")
@patch("src.server_stress.is_server_up")
@patch("src.server_stress.simulate_qps")
@patch("src.server_stress.stop_server")
def test_benchmark_qps_orchestration(mock_stop, mock_simulate, mock_is_up, mock_thread, mock_update, mock_temp_file):
    """
    Tests the main orchestration logic of `benchmark_qps`.
    """
    # Setup mocks
    mock_temp_file.return_value = "/fake/temp_file.txt"
    mock_is_up.return_value = True
    # Simulate results from QPS simulation
    mock_simulate.return_value = [
        {"duration_ms": 10, "error": None},
        {"duration_ms": 15, "error": "timeout"},
    ]

    results = server_stress.benchmark_qps(file_size=1000, reread_on_query=True, qps_rates=[10])

    # Verify the flow
    mock_temp_file.assert_called_once_with(1000)
    mock_update.assert_called_once_with(True, "/fake/temp_file.txt")
    mock_thread.assert_called_once()
    mock_is_up.assert_called_once()

    # 1 QPS rate, no warm-up
    assert mock_simulate.call_count == 2

    # Check that stop was called during cleanup
    mock_stop.assert_called_once()

    # Check the processed results
    assert len(results) == 1
    assert results[0]["file_size"] == 1000
    assert results[0]["qps"] == 10
    assert results[0]["avg_latency_ms"] == 5.0  # Only the successful one is counted for latency
    assert results[0]["failure_rate_percent"] == 50.0


@patch("src.server_stress.benchmark_qps")
@patch("src.server_stress.pd.DataFrame")
def test_main_flow(mock_df, mock_benchmark):
    """
    Tests the main function's logic of looping and saving results.
    """
    # Simulate benchmark_qps returning some data
    mock_benchmark.return_value = [{"qps": 10, "avg_latency_ms": 20}]

    server_stress.main()

    # Verify that benchmark_qps was called for each file size and reread mode
    assert mock_benchmark.call_count == len(server_stress.FILE_SIZES) * 2

    # Verify that pandas DataFrame was created and saved
    mock_df.assert_called_once()
    mock_df.return_value.to_csv.assert_called_once()


def test_start_server_thread_calls_tcpserver_and_starts():
    with patch("src.server_stress.TCPServer") as mock_tcp_server:
        mock_instance = mock_tcp_server.return_value
        server_stress.start_server_thread()
        mock_tcp_server.assert_called_once_with(
            server_stress.HOST,
            server_stress.PORT,
            server_stress.BASE_CONFIG.get("max_connections", 100),
            server_stress.BASE_CONFIG["filepath"],
            server_stress.BASE_CONFIG["reread_on_query"],
            server_stress.BASE_CONFIG.get("algorithm", "hash"),
            False,
            "",
            ""
        )
        mock_instance.start.assert_called_once()


def test_start_server_thread_logs_error_when_tcpserver_creation_fails():
    with patch("src.server_stress.TCPServer", side_effect=RuntimeError("Server failed to start")), \
            patch("src.server_stress.logging.error") as mock_log_error:
        server_stress.start_server_thread()
        mock_log_error.assert_called_once_with("Server thread error: Server failed to start")


# language: python
@patch("src.server_stress.os.remove")
@patch("src.server_stress.os.path.exists", return_value=True)
@patch("src.server_stress.time.sleep")
@patch("src.server_stress.stop_server")
@patch("src.server_stress.threading.Thread")
@patch("src.server_stress.update_config")
@patch("src.server_stress.temporary_file", return_value="/fake/temp_file.txt")
@patch("src.server_stress.is_server_up", return_value=True)
@patch("src.server_stress.simulate_qps", return_value=[])
def test_removes_temporary_file_on_cleanup(mock_simulate_qps, mock_is_server_up, mock_temporary_file,
                                           mock_update_config, mock_thread, mock_stop_server, mock_sleep,
                                           mock_path_exists, mock_os_remove):
    server_stress.benchmark_qps(file_size=10, reread_on_query=True, qps_rates=[1])
    mock_temporary_file.assert_called_once_with(10)
    mock_os_remove.assert_called_once_with("/fake/temp_file.txt")


@patch("src.server_stress.os.remove", side_effect=OSError("File removal failed"))
@patch("src.server_stress.os.path.exists", return_value=True)
@patch("src.server_stress.time.sleep")
@patch("src.server_stress.stop_server")
@patch("src.server_stress.threading.Thread")
@patch("src.server_stress.update_config")
@patch("src.server_stress.temporary_file", return_value="/fake/temp_file.txt")
@patch("src.server_stress.is_server_up", return_value=True)
@patch("src.server_stress.simulate_qps", return_value=[])
@patch("src.server_stress.logging.error")
def test_logs_error_when_file_removal_fails(mock_log_error, mock_simulate_qps, mock_is_server_up,
                                            mock_temporary_file, mock_update_config, mock_thread,
                                            mock_stop_server, mock_sleep, mock_path_exists, mock_os_remove):
    server_stress.benchmark_qps(file_size=10, reread_on_query=True, qps_rates=[1])
    mock_os_remove.assert_called_once_with("/fake/temp_file.txt")
    mock_log_error.assert_called_once_with("Cleanup failed: File removal failed")