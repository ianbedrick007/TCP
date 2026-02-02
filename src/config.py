"""
Loads config from config.ini file and returns them as a dictionary.
"""

import configparser
from typing import Dict, Any
from pathlib import Path
import logging
import os
import sys

config_log_dir = "/var/log" if sys.platform.startswith("linux") else os.path.join(os.path.dirname(__file__), "..",
                                                                                  "logs")
# Create logging directory if it does not exist
if not os.path.exists(config_log_dir):
    os.makedirs(config_log_dir)
log_file_path = os.path.abspath(os.path.join(config_log_dir, "config.log"))

logging.basicConfig(level=logging.DEBUG, filename=log_file_path, filemode='w',
                    format='%(asctime)s - %(levelname)s - %(message)s')


def load_config() -> Dict[str, Any]:
    """
    Load configuration settings from the config file.

    Returns:
        Dict[str, Any]: Configuration settings.

    Raises:
        FileNotFoundError: If the config file is not found
        ValueError: If the config option is missing
    """
    config = configparser.ConfigParser()
    config_path = Path(__file__).parent.parent / 'config.ini'

    if not config.read(config_path):
        raise FileNotFoundError(f"Configuration file '{config_path}' not found")

    try:
        project_root = Path(__file__).parent.parent
        cert_path = config.get('SSL', 'SSL_CERT', fallback='certs/ca.crt')
        key_path = config.get('SSL', 'SSL_KEY', fallback='certs/ca.key')
        settings_dict = {
            'filepath': config.get('SETTINGS', 'LINUXPATH'),
            'max_payload_size': config.getint('SERVER', 'MAX_PAYLOAD_SIZE'),
            'max_connections': config.getint('SERVER', 'MAX_CONNECTIONS'),
            'port': config.getint('SERVER', 'PORT'),
            'host': config.get('SERVER', 'HOST', fallback='localhost'),
            'reread_on_query': config.getboolean('SETTINGS', 'REREAD_ON_QUERY'),
            'ssl_enabled': config.getboolean('SETTINGS', 'SSL_ENABLED'),
            'ssl_method': config.get('SSL', 'SSL_METHOD', fallback='TLS'),
            'cert_file': str(project_root / cert_path) if cert_path else None,
            'key_file': str(project_root / key_path) if key_path else None,
            'algorithm': config.get('SETTINGS', 'ALGORITHM', fallback='naive'),
        }
        logging.debug(f"Configuration loaded: {settings_dict}")
        return settings_dict
    except Exception as e:
        raise ValueError(f"Missing or invalid configuration option: {e}")


def main():
    """
    Main function to load and print the configuration.
    Handles and logs any exceptions during loading.
    """
    try:
        config = load_config()
        print("Configuration loaded successfully:")
        for key, value in config.items():
            print(f"{key}: {value}")
    except Exception as e:
        logging.error(f"Error loading configuration: {e}")
        print(f"Error loading configuration: {e}")


if __name__ == "__main__":
    main()
