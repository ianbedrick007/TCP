import socket
import ssl
from unittest.mock import MagicMock, mock_open

import pytest

from src.client import run_client


@pytest.fixture
def mock_client_config():
    """Provides a default, mutable configuration dictionary for client tests."""
    return {
        "host": "127.0.0.1",
        "port": 8081,
        "max_payload_size": 1024,
        "ssl_enabled": False,
        "cert_file": "certs/cert.pem",
    }


@pytest.fixture
def mock_client_dependencies(mocker, mock_client_config):
    """A master fixture to mock all external dependencies of client.py."""
    # Mock configuration loading and capture the mock
    mock_load_config = mocker.patch("src.client.load_config", return_value=mock_client_config)

    # Mock networking
    mock_socket_instance = MagicMock(spec=socket.socket)
    mocker.patch("socket.socket", return_value=mock_socket_instance)

    # Mock SSL
    mock_ssl_context = MagicMock(spec=ssl.SSLContext)
    mock_ssl_context.wrap_socket.return_value = mock_socket_instance
    mocker.patch("ssl.create_default_context", return_value=mock_ssl_context)

    # Mock file I/O for results.txt
    mock_open_func = mocker.patch("builtins.open", mock_open())

    # Mock logging to prevent actual file I/O
    mocker.patch("logging.basicConfig")

    return {
        "socket": mock_socket_instance,
        "ssl_context": mock_ssl_context,
        "open": mock_open_func,
        "load_config": mock_load_config,
    }


# --- Test Class ---

class TestRunClient:
    """Groups all tests for the run_client function."""

    def test_run_client_success_flow(self, mock_client_dependencies, capsys):
        """
        Tests the client's happy path: connect, send, receive, log, and write to results.
        """
        mock_socket = mock_client_dependencies["socket"]
        mock_socket.recv.return_value = b"STRING EXISTS\n"

        run_client()

        mock_socket.connect.assert_called_once_with(("127.0.0.1", 8080))
        mock_socket.send.assert_called_once_with(b"String")
        mock_socket.recv.assert_called_once_with(1024)
        mock_socket.close.assert_called_once()

        # Assert: Verify file writing
        mock_open_func = mock_client_dependencies["open"]

        assert any(
            call.args[0].endswith("results.txt") and  # Positional arg 0: path
            call.args[1] == "a" and  # Positional arg 1: mode
            call.kwargs == {"encoding": "utf-8"}  # Keyword args
            for call in mock_open_func.call_args_list
        ), "results.txt was not opened correctly in append mode"

        file_handle = mock_open_func()
        file_handle.write.assert_called_once_with("Searched: 'String', Response: 'STRING EXISTS\n'\n")

        # Verify console output
        captured = capsys.readouterr()
        assert "Sent: 'String'" in captured.out
        assert "Server says: STRING EXISTS" in captured.out
        assert "Disconnected." in captured.out

    def test_run_client_ssl_enabled(self, mock_client_dependencies, mocker):
        """
        Tests that the client correctly initializes an SSL connection when configured.
        """
        ssl_config = mock_client_dependencies["load_config"].return_value
        ssl_config["ssl_enabled"] = True
        mocker.patch("src.client.load_config", return_value=ssl_config)
        mocker.patch("src.client.SSL_ENABLED", True)

        run_client()

        # Verify SSL context creation
        mock_ssl_context = mock_client_dependencies["ssl_context"]
        ssl.create_default_context.assert_called_once_with(ssl.Purpose.SERVER_AUTH)

        call_args, call_kwargs = mock_ssl_context.load_verify_locations.call_args
        assert call_kwargs['cafile'].endswith('cert.pem')

        mock_ssl_context.wrap_socket.assert_called_once_with(
            mock_client_dependencies["socket"], server_hostname="127.0.0.1"
        )

        # Verify connection still proceeds
        mock_socket = mock_client_dependencies["socket"]
        mock_socket.connect.assert_called_once()
        mock_socket.send.assert_called_once()
        mock_socket.close.assert_called_once()

    def test_run_client_connection_refused(self, mock_client_dependencies, capsys):
        """
        Tests that the client handles a ConnectionRefusedError gracefully.
        """
        mock_socket = mock_client_dependencies["socket"]
        mock_socket.connect.side_effect = ConnectionRefusedError("Connection refused")

        run_client()

        # Verify user-friendly output
        captured = capsys.readouterr()
        assert "Couldn't connect. Is the server running?" in captured.out

        # Assert that the main logic was skipped
        mock_socket.send.assert_not_called()
        mock_socket.recv.assert_not_called()

        # Assert that cleanup still happened
        mock_socket.close.assert_called_once()

    def test_run_client_generic_exception(self, mock_client_dependencies, caplog):
        """
        Tests that the client handles a generic exception during communication.
        """
        mock_socket = mock_client_dependencies["socket"]
        mock_socket.send.side_effect = Exception("A generic error occurred")

        run_client()

        # Assert: Verify error logging
        assert "Error: A generic error occurred" in caplog.text

        # Assert that cleanup still happened
        mock_socket.close.assert_called_once()
