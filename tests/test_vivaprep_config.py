"""Tests for VivaPrep config (suites/vivaprep/config.py).

These tests never read the real .env: each one writes a small .env into pytest's tmp_path.
monkeypatch removes VIVAPREP_* variables from the environment for one test only,
so values from your shell can't leak in. The token used here is fake.
"""

import pytest

from suites.vivaprep.config import load_config

FAKE_TOKEN = "fake-token-for-tests-123"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Before every test in this file: remove VIVAPREP_* variables (restored after the test)."""
    monkeypatch.delenv("VIVAPREP_API_URL", raising=False)
    monkeypatch.delenv("VIVAPREP_API_TOKEN", raising=False)


def write_env_file(folder, text):
    """Write `text` to a .env file in `folder` and return its path."""
    path = folder / ".env"
    path.write_text(text, encoding="utf-8")
    return path


def test_values_are_read_from_env_file(tmp_path):
    env_file = write_env_file(tmp_path, f"VIVAPREP_API_URL=http://127.0.0.1:8000/\nVIVAPREP_API_TOKEN={FAKE_TOKEN}\n")

    config = load_config(env_file)

    assert config.api_url == "http://127.0.0.1:8000"  # trailing slash removed
    assert config.api_token.get_secret_value() == FAKE_TOKEN


def test_missing_token_raises_clear_error(tmp_path):
    # Same as .env.example: the token line exists but is empty.
    env_file = write_env_file(tmp_path, "VIVAPREP_API_URL=http://127.0.0.1:8000\nVIVAPREP_API_TOKEN=\n")

    with pytest.raises(ValueError, match="VIVAPREP_API_TOKEN is not set"):
        load_config(env_file)


def test_token_is_hidden_when_printed(tmp_path):
    env_file = write_env_file(tmp_path, f"VIVAPREP_API_URL=http://127.0.0.1:8000\nVIVAPREP_API_TOKEN={FAKE_TOKEN}\n")

    config = load_config(env_file)

    # str() is what print() and f-strings use; repr() is what logs and debuggers show.
    assert FAKE_TOKEN not in str(config)
    assert FAKE_TOKEN not in repr(config)
