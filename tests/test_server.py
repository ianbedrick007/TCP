import importlib
import os
import signal
import socket
import ssl
from unittest.mock import MagicMock, patch

import pytest

from src.server import (TCPServer, HOST, MAX_CONNECTIONS, PORT, FILE_PATH, REREAD_ON_QUERY, ALGO_SELECTED, SSL_ENABLED,
                        CERT_FILE, KEY_FILE,
                        create_signal_handler, load_file, main)


@pytest.fixture
def temp_file(tmpdir):
    file_path = os.path.join(tmpdir, "test.txt")
    with open(file_path, "w") as f:
        f.write("apple\n")
        f.write("banana\n")
        f.write("cherry\n")
    return file_path


def test_load_file(temp_file):
    lines = load_file(temp_file)
    assert set(lines) == {"apple", "banana", "cherry"}


def test_load_file_not_found():
    with pytest.raises(FileNotFoundError):
        load_file("non_existent_file.txt")


@pytest.fixture
def server(temp_file):
    with patch('src.server.socket') as mock_socket_module:
        mock_socket_instance = mock_socket_module.socket.return_value
        # Configure the mock to behave like a stream socket to avoid NotImplementedError
        mock_socket_instance.getsockopt.return_value = socket.SOCK_STREAM
        server = TCPServer(
            host="127.0.0.1",
            port=8080,
            max_connections=5,
            file_path=temp_file,
            reread_on_query=False,
            algorithm="naive",
            ssl_enabled=False,  # Explicitly disable SSL for tests
            cert_file="",
            key_file="")
        server.preloaded_lines = load_file(temp_file)
        yield server


def test_search_string_exists(server):
    result = server.search_string("apple")
    with open(server.file_path, "r") as file:
        lines = [line.strip() for line in file.readlines()]
        print(lines)
    assert result == "STRING EXISTS\n"


def test_search_string_not_found(server):
    result = server.search_string("orange")
    assert result == "STRING NOT FOUND\n"


def test_search_string_reread_on_query(server, temp_file):
    server.reread_on_query = True
    result = server.search_string("banana")
    with open(temp_file, "r") as file:
        lines = [line.strip() for line in file.readlines()]
        print(lines)
    assert result == "STRING EXISTS\n"
    with open(temp_file, "w") as f:
        f.write("new content\n")
    result = server.search_string("banana")
    assert result == "STRING NOT FOUND\n"


def test_search_string_file_not_found(server):
    server.reread_on_query = True
    server.file_path = "non_existent_file.txt"
    result = server.search_string("any")
    assert result == "File not found"


def test_handle_client(server):
    # The server fixture sets up with reread_on_query=False, so preloaded_lines will be used.
    mock_socket = MagicMock(autospec=socket.socket)
    mock_socket.recv.side_effect = [b"apple\n", b""]
    server.handle_client(mock_socket, ("127.0.0.1", 12345))
    mock_socket.sendall.assert_called_with(b"STRING EXISTS\n")


def test_handle_client_timeout(server):
    mock_socket = MagicMock(autospec=socket.socket)
    mock_socket.recv.side_effect = socket.timeout
    server.handle_client(mock_socket, ("127.0.0.1", 12345))
    # No data sent back, just logs a warning
    mock_socket.sendall.assert_not_called()


def test_shutdown(server):
    mock_socket = MagicMock(socket.socket)
    server.active_clients.append((mock_socket, ("127.0.0.1", 12345)))
    server.shutdown()
    assert server.shutdown_event.is_set()
    mock_socket.sendall.assert_called_with(b"Server is shutting down\n")
    mock_socket.close.assert_called_once()


def test_bind_success(temp_file):
    with patch('src.server.socket') as mock_socket_module:
        mock_socket_instance = mock_socket_module.socket.return_value
        TCPServer(
            host="127.0.0.1", port=8080, max_connections=5,
            file_path=temp_file, reread_on_query=False, algorithm="naive",
            ssl_enabled=False, cert_file="", key_file=""
        )
        mock_socket_instance.bind.assert_called_with(("127.0.0.1", 8080))


def test_bind_os_error(temp_file):
    with patch('socket.socket') as mock_socket_class:
        mock_socket_instance = mock_socket_class.return_value
        mock_socket_instance.bind.side_effect = OSError("Address already in use")
        with pytest.raises(RuntimeError, match='Failed to bind'):
            TCPServer(
                host="127.0.0.1",
                port=8080,
                max_connections=5,
                file_path=temp_file,
                reread_on_query=False,
                algorithm="naive",
                ssl_enabled=False, cert_file="", key_file=""
            )
        mock_socket_instance.close.assert_called_once()


def test_create_signal_handler(server):
    handler = create_signal_handler(server)
    with patch.object(server, 'shutdown') as mock_shutdown, \
            patch('sys.exit') as mock_exit:
        handler(signal.SIGINT, None)
        mock_shutdown.assert_called_once()
        mock_exit.assert_called_with(0)


@patch('src.server.TCPServer')
@patch('src.server.create_signal_handler')
@patch('signal.signal')
def test_main(mock_signal, mock_create_handler, mock_tcp_server):
    mock_server_instance = mock_tcp_server.return_value
    mock_handler_instance = mock_create_handler.return_value

    main()

    mock_tcp_server.assert_called_once_with(HOST, PORT, MAX_CONNECTIONS, FILE_PATH, REREAD_ON_QUERY, ALGO_SELECTED,
                                            SSL_ENABLED, CERT_FILE, KEY_FILE)
    mock_create_handler.assert_called_once_with(mock_server_instance)
    mock_signal.assert_any_call(signal.SIGINT, mock_handler_instance)
    mock_signal.assert_any_call(signal.SIGTERM, mock_handler_instance)
    mock_server_instance.start.assert_called_once()


@patch('src.server.requests.get')
@patch('src.server.threading.Thread')
def test_start_downloads_and_preloads_file(mock_thread, mock_requests_get, server):
    server.shutdown_event.set()  # Prevent server loop
    mock_response = MagicMock()
    mock_response.iter_content.return_value = [b"line1\n", b"line2\n"]
    mock_requests_get.return_value = mock_response
    server.reread_on_query = False
    server.start()
    mock_requests_get.assert_called_once_with("https://tests.quantitative-analysis.com/200k.txt", stream=True)
    with open(server.file_path, "r") as f:
        content = f.read()
    assert content == "line1\nline2\n"
    assert set(server.preloaded_lines) == {"line1", "line2"}
    mock_thread.assert_not_called()


def test_log_dir_selection():
    with patch('sys.platform', 'win32'):
        import src.server
        importlib.reload(src.server)

        expected = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "logs"))
        actual = os.path.abspath(src.server.log_dir)
        assert actual == expected


def test_ssl_enabled_wraps_socket_with_cert_and_key(server):
    server.ssl_enabled = True
    server.cert_file = "valid_cert.pem"
    server.key_file = "valid_key.pem"
    server.shutdown_event.set()  # Prevent server loop
    mock_response = MagicMock()
    mock_response.iter_content.return_value = [b"line1\n"]
    with patch('src.server.requests.get', return_value=mock_response), \
            patch('src.server.os.path.exists', return_value=True), \
            patch('src.server.ssl.SSLContext.load_cert_chain') as mock_load_cert_chain, \
            patch('src.server.ssl.SSLContext.wrap_socket') as mock_wrap_socket:
        server.start()
        mock_load_cert_chain.assert_called_once_with(certfile="valid_cert.pem", keyfile="valid_key.pem")
        mock_wrap_socket.assert_called_once()


def test_ssl_enabled_missing_cert_or_key_exits(server):
    server.ssl_enabled = True
    server.cert_file = "missing_cert.pem"
    server.key_file = "missing_key.pem"
    server.shutdown_event.set()
    mock_response = MagicMock()
    mock_response.iter_content.return_value = [b"line\n"]

    def exists_side_effect(path):
        return False if path in (server.cert_file, server.key_file) else True

    with patch('src.server.requests.get', return_value=mock_response), \
            patch('src.server.os.path.exists', side_effect=exists_side_effect), \
            patch('sys.exit'):
        server.start()


def test_ssl_handshake_error_logs_and_exits(server):
    server.ssl_enabled = True
    server.cert_file = "valid_cert.pem"
    server.key_file = "valid_key.pem"
    server.shutdown_event.set()
    mock_response = MagicMock()
    mock_response.iter_content.return_value = [b"line\n"]
    with patch('src.server.requests.get', return_value=mock_response), \
            patch('src.server.os.path.exists', return_value=True), \
            patch('src.server.ssl.SSLContext.load_cert_chain', side_effect=ssl.SSLError("Handshake failed")), \
            patch('sys.exit') as mock_exit, \
            patch('src.server.logging.error') as mock_log_error:
        server.start()
        mock_log_error.assert_any_call("SSL Handshake Error: ('Handshake failed',). ")
        mock_exit.assert_called_once_with(1)


def test_ssl_disabled_logs_info(server):
    server.ssl_enabled = False
    server.shutdown_event.set()
    mock_response = MagicMock()
    mock_response.iter_content.return_value = [b"line\n"]
    with patch('src.server.requests.get', return_value=mock_response), \
            patch('src.server.logging.info') as mock_log_info:
        server.start()
        mock_log_info.assert_any_call("SSL is not enabled for the server")


# language: python
def test_raises_error_for_unsupported_algorithm(tmp_path):
    file_path = tmp_path / "test.txt"
    file_path.write_text("apple\n")
    with patch('src.server.socket'):
        with pytest.raises(ValueError, match=r"Algorithm unsupported_algo is not supported\. must be one of"):
            TCPServer(
                host="127.0.0.1",
                port=8080,
                max_connections=5,
                file_path=str(file_path),
                reread_on_query=False,
                algorithm="unsupported_algo",
                ssl_enabled=False,
                cert_file="",
                key_file=""
            )


def test_accepts_supported_algorithm_and_finds_string(tmp_path):
    file_path = tmp_path / "test.txt"
    file_path.write_text("apple\nbanana\n")
    with patch('src.server.socket'):
        server = TCPServer(
            host="127.0.0.1",
            port=8080,
            max_connections=5,
            file_path=str(file_path),
            reread_on_query=True,
            algorithm="naive",
            ssl_enabled=False,
            cert_file="",
            key_file=""
        )
        result = server.search_string("apple")
        assert result == "STRING EXISTS\n"


def test_accepts_client_connection_and_starts_thread(server):
    mock_response = MagicMock()
    mock_response.iter_content.return_value = [b"line\n"]
    mock_client_socket = MagicMock()
    mock_addr = ("127.0.0.1", 12345)

    mock_server_socket = MagicMock()
    mock_server_socket.accept.return_value = (mock_client_socket, mock_addr)
    server.server_socket = mock_server_socket
    server.shutdown_event.clear()

    with patch('src.server.requests.get', return_value=mock_response), \
            patch('src.server.threading.Thread') as mock_thread:
        mock_thread_instance = mock_thread.return_value
        mock_thread_instance.start.side_effect = lambda: server.shutdown_event.set()
        server.start()

        mock_server_socket.accept.assert_called()
        mock_thread.assert_called_once_with(
            target=server.handle_client,
            args=(mock_client_socket, mock_addr),
            daemon=True
        )
        mock_thread_instance.start.assert_called_once()


def test_handles_socket_timeout_gracefully(server):
    mock_response = MagicMock()
    mock_response.iter_content.return_value = [b"line\n"]

    mock_server_socket = MagicMock()
    mock_server_socket.accept.side_effect = [socket.timeout(), RuntimeError("stop")]
    server.server_socket = mock_server_socket
    server.shutdown_event.clear()

    with patch('src.server.requests.get', return_value=mock_response):
        server.start()

    mock_server_socket.accept.assert_called()


def test_logs_error_on_unexpected_exception(server):
    mock_response = MagicMock()
    mock_response.iter_content.return_value = [b"line\n"]

    mock_server_socket = MagicMock()
    mock_server_socket.accept.side_effect = RuntimeError("Unexpected error")
    server.server_socket = mock_server_socket
    server.shutdown_event.clear()

    with patch('src.server.requests.get', return_value=mock_response), \
            patch('src.server.logging.error') as mock_log_error:
        server.start()
        mock_log_error.assert_any_call(
            "Error in server loop: catching classes that do not inherit from BaseException is not allowed")


def test_logs_error_and_exits_on_preload_exception(tmp_path):
    file_path = tmp_path / "test.txt"
    file_path_str = str(file_path)
    with patch('src.server.socket') as mock_socket_module:
        mock_socket_instance = mock_socket_module.socket.return_value
        mock_response = MagicMock()
        mock_response.iter_content.return_value = [b"line\n"]
        with patch('src.server.requests.get', return_value=mock_response), \
                patch('src.server.load_file', side_effect=Exception("Unexpected error")), \
                patch('src.server.logging.error') as mock_log_error, \
                patch('src.server.sys.exit'):
            server = TCPServer(
                host="127.0.0.1",
                port=8080,
                max_connections=5,
                file_path=file_path_str,
                reread_on_query=False,
                algorithm="naive",
                ssl_enabled=False,
                cert_file="",
                key_file=""
            )
            server.start()
            mock_log_error.assert_called_once_with("Error: Unexpected error")
            mock_socket_instance.close.assert_called_once()


def test_logs_error_when_file_path_is_missing_and_does_not_close_socket():
    with patch('src.server.socket') as mock_socket_module:
        mock_socket_instance = mock_socket_module.socket.return_value
        mock_response = MagicMock()
        mock_response.iter_content.return_value = [b"line\n"]
        with patch('src.server.requests.get', return_value=mock_response), \
                patch('src.server.logging.error') as mock_log_error:
            server = TCPServer(
                host="127.0.0.1",
                port=8080,
                max_connections=5,
                file_path="",
                reread_on_query=False,
                algorithm="naive",
                ssl_enabled=False,
                cert_file="",
                key_file=""
            )
            server.start()
            mock_log_error.assert_any_call("No file path provided")
            mock_socket_instance.close.assert_not_called()
