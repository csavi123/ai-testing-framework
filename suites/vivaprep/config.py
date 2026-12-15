"""VivaPrep settings: API URL and token, read from .env (git-ignored, never committed).

See .env.example for the variable names.
"""

import os
from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, SecretStr

# The repo root is two folders up from this file: suites/vivaprep/config.py
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = REPO_ROOT / ".env"


class VivaPrepConfig(BaseModel):
    """Settings the runner needs to call VivaPrep."""

    model_config = ConfigDict(extra="forbid")

    # Base URL of the VivaPrep API, without a trailing slash, e.g. http://127.0.0.1:8000
    api_url: str
    # SecretStr hides the value when printed or logged: it shows '**********'.
    # Only .get_secret_value() returns the real token (used once, for the request header).
    api_token: SecretStr


def read_setting(name, file_values):
    """Return a setting from the environment, else from the .env file values. Empty if missing.

    The environment wins, so a value can be overridden for one run without editing .env.
    """
    value = os.environ.get(name)
    if not value:
        value = file_values.get(name)
    if value is None:
        return ""
    return value.strip()


def load_config(env_file=DEFAULT_ENV_FILE):
    """Read the VivaPrep URL and token. Raises ValueError naming any missing variable (never its value)."""
    # dotenv_values reads the file into a dict without changing os.environ,
    # so tests can point env_file at a temporary file and never touch the real .env.
    file_values = dotenv_values(env_file)

    api_url = read_setting("VIVAPREP_API_URL", file_values)
    if not api_url:
        raise ValueError("VIVAPREP_API_URL is not set: add it to .env (see .env.example)")

    api_token = read_setting("VIVAPREP_API_TOKEN", file_values)
    if not api_token:
        raise ValueError("VIVAPREP_API_TOKEN is not set: add it to .env (see .env.example)")

    # Strip a trailing slash so the runner can safely build api_url + "/ask".
    return VivaPrepConfig(api_url=api_url.rstrip("/"), api_token=api_token)
