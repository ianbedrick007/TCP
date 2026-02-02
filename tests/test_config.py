# tests/test_config.py

import configparser
import os
from pathlib import Path
from unittest.mock import MagicMock
from unittest.mock import call

import pytest

from src.config import load_config
from src.config import main


@pytest.fixture
def mock_config_parser(monkeypatch):
    """A pytest fixture to mock the configparser.ConfigParser."""
    mock_parser_instance = MagicMock()
    mock_parser_class = MagicMock(return_value=mock_parser_instance)
    monkeypatch.setattr(configparser, 'ConfigParser', mock_parser_class)
    return mock_parser_instance


def test_load_config_success(mock_config_parser):
    """
    Tests successful loading of a complete and valid configuration.
    """
    mock_config_parser.read.return_value = True

    config_values = {
        ('SETTINGS', 'LINUXPATH'): '/var/data/files.txt',
        ('SERVER', 'HOST', 'localhost'): '192.168.1.1',
        ('SSL', 'SSL_METHOD', 'TLS'): 'TLSv1.3',
        ('SSL', 'SSL_CERT', 'certs/ca.crt'): 'certs/cert.pem',
        ('SSL', 'SSL_KEY', 'certs/ca.key'): 'certs/key.pem',
        ('SETTINGS', 'ALGORITHM', 'naive'): 'kmp',
    }
    int_values = {
        ('SERVER', 'MAX_PAYLOAD_SIZE'): 4096,
        ('SERVER', 'MAX_CONNECTIONS'): 50,
        ('SERVER', 'PORT'): 9999,
    }
    bool_values = {
        ('SETTINGS', 'REREAD_ON_QUERY'): True,
        ('SETTINGS', 'SSL_ENABLED'): True,
    }

    def get_side_effect(section, option, fallback=None):
        # Handle cases where fallback is provided in the call
        if fallback is not None:
            return config_values.get((section, option, fallback), fallback)
        return config_values.get((section, option))

    mock_config_parser.get.side_effect = get_side_effect
    mock_config_parser.getint.side_effect = lambda s, o: int_values.get((s, o))
    mock_config_parser.getboolean.side_effect = lambda s, o: bool_values.get((s, o))

    settings = load_config()

    expected_settings = {
        'filepath': '/var/data/files.txt',
        'max_payload_size': 4096,
        'max_connections': 50,
        'port': 9999,
        'host': '192.168.1.1',
        'reread_on_query': True,
        'ssl_enabled': True,
        'ssl_method': 'TLSv1.3',
        'cert_file': str(Path(__file__).parent.parent / 'certs/cert.pem'),
        'key_file': str(Path(__file__).parent.parent / 'certs/key.pem'),
        'algorithm': 'kmp',
    }
    assert settings == expected_settings


def test_load_config_file_not_found(mock_config_parser):
    """
    Tests that FileNotFoundError is raised if the config file cannot be read.
    """
    mock_config_parser.read.return_value = False

    with pytest.raises(FileNotFoundError, match="Configuration file .* not found"):
        load_config()


def test_load_config_missing_required_option(mock_config_parser):
    """
    Tests that ValueError is raised if a required option is missing.
    """
    mock_config_parser.read.return_value = True
    mock_config_parser.getint.side_effect = configparser.NoOptionError('PORT', 'SERVER')

    with pytest.raises(ValueError, match="Missing or invalid configuration option"):
        load_config()


def test_load_config_invalid_value_type(mock_config_parser):
    """
    Tests that ValueError is raised for values that cannot be converted to the correct type.
    """
    # --- Arrange ---
    mock_config_parser.read.return_value = True
    mock_config_parser.getint.side_effect = ValueError("Cannot convert 'abc' to int")

    with pytest.raises(ValueError, match="Missing or invalid configuration option"):
        load_config()


def test_load_config_uses_fallbacks(mock_config_parser):
    """
    Tests that fallback values are correctly used when options are not in the config.
    """
    mock_config_parser.read.return_value = True

    config_data = {
        'SETTINGS': {'LINUXPATH': '/path', 'REREAD_ON_QUERY': 'yes', 'SSL_ENABLED': 'no'},
        'SERVER': {'MAX_PAYLOAD_SIZE': '1024', 'MAX_CONNECTIONS': '10', 'PORT': '8080'},
        'SSL': {}
    }
    mock_config_parser.get.side_effect = lambda s, o, fallback=None: config_data.get(s, {}).get(o, fallback)
    mock_config_parser.getint.side_effect = lambda s, o: int(config_data[s][o])
    mock_config_parser.getboolean.side_effect = lambda s, o: config_data[s][o] == 'yes'

    settings = load_config()

    assert settings['host'] == 'localhost'
    assert settings['algorithm'] == 'naive'
    assert settings['ssl_method'] == 'TLS'

    expected_cert_suffix = os.path.join('certs', 'ca.crt')
    expected_key_suffix = os.path.join('certs', 'ca.key')
    assert settings['cert_file'].endswith(expected_cert_suffix)
    assert settings['key_file'].endswith(expected_key_suffix)


def test_load_config_no_ssl_cert_path(mock_config_parser):
    """
    Tests that cert_file and key_file are None when the config values are empty.
    """
    mock_config_parser.read.return_value = True

    mock_config_parser.get.side_effect = lambda section, option, fallback=None: \
        '' if section == 'SSL' else 'dummy_value'
    mock_config_parser.getint.return_value = 1
    mock_config_parser.getboolean.return_value = True

    settings = load_config()

    assert settings['cert_file'] is None
    assert settings['key_file'] is None


class TestMainExecution:
    """
    Tests for the main execution block of the config loader.
    """

    def test_main_success_path(self, mocker):
        """
        Verify that when load_config succeeds, the configuration is printed to the console.
        """
        # Mock the function that main() calls
        sample_config = {"host": "127.0.0.1", "port": 8080}
        mocker.patch("src.config.load_config", return_value=sample_config)

        # Mock the 'print' function to capture its output
        mock_print = mocker.patch("builtins.print")

        main()

        # Verify that print was called with the expected sequence of messages
        expected_calls = [
            call("Configuration loaded successfully:"),
            call("host: 127.0.0.1"),
            call("port: 8080"),
        ]
        mock_print.assert_has_calls(expected_calls, any_order=False)

    def test_main_failure_path(self, mocker, caplog):
        """
        Verify that when load_config fails, an error is logged and printed.
        """
        # Mock load_config to raise an exception
        error_message = "Config file is corrupted"
        mocker.patch("src.config.load_config", side_effect=Exception(error_message))

        # Mock the 'print' function
        mock_print = mocker.patch("builtins.print")

        main()

        # Verify the error was logged correctly
        assert f"Error loading configuration: {error_message}" in caplog.text

        # Verify the error was printed to the console
        mock_print.assert_called_once_with(f"Error loading configuration: {error_message}")
