"""Configuration from the environment and the refusals."""

import pytest

from ovenbird_mcp.config import ConfigError, Settings

TOKEN = "t" * 40


def test_url_is_required() -> None:
    """Without OVENBIRD_URL the server refuses to start."""
    with pytest.raises(ConfigError, match="OVENBIRD_URL"):
        Settings.from_env({})


def test_defaults() -> None:
    """Actions are off, there is no token and the trailing slash is dropped."""
    settings = Settings.from_env({"OVENBIRD_URL": "http://ovenbird.local:8080/"})
    assert settings.url == "http://ovenbird.local:8080"
    assert settings.token is None
    assert settings.actions is False
    assert settings.timeout_s > 0


@pytest.mark.parametrize("value", ["on", "ON", "true", "1", "yes"])
def test_actions_switch_on(value: str) -> None:
    """The documented spellings switch the action tools on."""
    env = {"OVENBIRD_URL": "http://localhost:8080", "OVENBIRD_MCP_ACTIONS": value}
    assert Settings.from_env(env).actions is True


@pytest.mark.parametrize("value", ["", "off", "0", "no", "maybe"])
def test_actions_stay_off(value: str) -> None:
    """Anything else leaves the action tools off."""
    env = {"OVENBIRD_URL": "http://localhost:8080", "OVENBIRD_MCP_ACTIONS": value}
    assert Settings.from_env(env).actions is False


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://[::1]:8080",
        "http://192.168.1.20:8080",
        "http://10.0.0.5",
        "http://172.16.3.4",
        "http://ovenbird.local:8080",
        "http://ovenbird:8080",
        "https://ovenbird.example.org",
    ],
)
def test_token_allowed(url: str) -> None:
    """A token goes over https, loopback, private addresses and LAN names."""
    settings = Settings.from_env({"OVENBIRD_URL": url, "OVENBIRD_TOKEN": TOKEN})
    assert settings.token == TOKEN


@pytest.mark.parametrize(
    "url", ["http://example.org", "http://8.8.8.8:8080", "http://heat.example.com:8080"]
)
def test_token_refused_over_plain_public_http(url: str) -> None:
    """A token over http to a public host is refused, and the token is not echoed."""
    with pytest.raises(ConfigError, match="https") as caught:
        Settings.from_env({"OVENBIRD_URL": url, "OVENBIRD_TOKEN": TOKEN})
    assert TOKEN not in str(caught.value)


def test_public_http_without_token_is_allowed() -> None:
    """Without a token there is nothing to leak."""
    assert Settings.from_env({"OVENBIRD_URL": "http://example.org"}).token is None


@pytest.mark.parametrize("url", ["ovenbird.local", "ftp://ovenbird.local", "http://"])
def test_bad_url(url: str) -> None:
    """Only http and https URLs with a host are accepted."""
    with pytest.raises(ConfigError, match="OVENBIRD_URL"):
        Settings.from_env({"OVENBIRD_URL": url})


@pytest.mark.parametrize("url", ["http://admin:secret@ovenbird.local", "https://user@pump.example"])
def test_credentials_in_the_url_are_refused(url: str) -> None:
    """A URL with a user name or password is refused, and the error does not repeat it."""
    with pytest.raises(ConfigError, match="OVENBIRD_TOKEN") as excinfo:
        Settings.from_env({"OVENBIRD_URL": url})
    assert "secret" not in str(excinfo.value)


def test_blank_token_is_no_token() -> None:
    """An empty OVENBIRD_TOKEN means authentication is off."""
    env = {"OVENBIRD_URL": "http://localhost", "OVENBIRD_TOKEN": "  "}
    assert Settings.from_env(env).token is None


def test_timeout_setting() -> None:
    """The request timeout can be set and must be a positive number."""
    env = {"OVENBIRD_URL": "http://localhost", "OVENBIRD_MCP_TIMEOUT_S": "7.5"}
    assert Settings.from_env(env).timeout_s == 7.5
    with pytest.raises(ConfigError, match="OVENBIRD_MCP_TIMEOUT_S"):
        Settings.from_env({**env, "OVENBIRD_MCP_TIMEOUT_S": "0"})


def test_repr_hides_the_token() -> None:
    """The token never shows in a repr."""
    settings = Settings.from_env({"OVENBIRD_URL": "http://localhost", "OVENBIRD_TOKEN": TOKEN})
    assert TOKEN not in repr(settings)
