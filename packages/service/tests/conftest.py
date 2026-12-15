from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import pytest
from starlette.testclient import TestClient, WebSocketTestSession

from ovenbird.config import Settings, load_settings
from ovenbird.configstore import apply as configstore_apply


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Strip OVENBIRD_* variables and point the options file at a missing path for every test."""
    for name in list(os.environ):
        if name.startswith("OVENBIRD_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("OVENBIRD_OPTIONS_FILE", str(tmp_path / "no-options.json"))


@pytest.fixture(autouse=True)
def control_starts_on(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Let auto installations start switched on, except in tests marked ``start_off``."""
    if request.node.get_closest_marker("start_off") is None:
        monkeypatch.setattr(configstore_apply, "_start_off", lambda store, mode, now: None)


LOOPBACK_URL = "http://127.0.0.1"


@pytest.fixture(autouse=True)
def loopback_test_client(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the test client name a loopback ``Host``, as a browser on the service's address does.

    Without an admin password the service serves only loopback hosts and the hosts of
    allowed origins (DNS rebinding), and Starlette's test client names ``testserver``.
    A client built with an explicit ``base_url`` keeps it, and its WebSocket handshakes
    name the same host.
    """
    init = TestClient.__init__
    connect = TestClient.websocket_connect

    def loopback_init(
        self: TestClient, app: Any, base_url: str = LOOPBACK_URL, **kwargs: Any
    ) -> None:
        """Build the client with a loopback base URL unless one is given."""
        init(self, app, base_url, **kwargs)

    def same_host_connect(
        self: TestClient, url: str, *args: Any, **kwargs: Any
    ) -> WebSocketTestSession:
        """Open a WebSocket on the client's own host for a relative URL."""
        base = str(self.base_url).replace("http", "ws", 1)
        return connect(self, urljoin(base, url), *args, **kwargs)

    monkeypatch.setattr(TestClient, "__init__", loopback_init)
    monkeypatch.setattr(TestClient, "websocket_connect", same_host_connect)


@pytest.fixture
def make_settings(tmp_path: Path) -> Callable[..., Settings]:
    """Provide a factory that builds Settings under tmp_path with an ephemeral HTTP port."""

    def factory(**overrides: Any) -> Settings:
        """Build Settings from the tmp_path defaults, overridden by keyword arguments."""
        values: dict[str, Any] = {
            "data_dir": tmp_path / "data",
            "ui_dir": tmp_path / "ui",
            "http_port": 0,
        }
        values.update(overrides)
        return load_settings(**values)

    return factory


BROKER_ENV = "OVENBIRD_TEST_MQTT"


def free_port() -> int:
    """Return a currently free TCP port on the loopback interface."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_port(host: str, port: int, timeout: float = 10.0) -> None:
    """Block until a TCP connection to host:port succeeds, or raise after timeout seconds."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.05)
    raise RuntimeError(f"broker at {host}:{port} did not come up")


@pytest.fixture(scope="module")
def broker(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[str, int]]:
    """Yield the host and port of an MQTT broker, from OVENBIRD_TEST_MQTT or a spawned mosquitto."""
    configured = os.environ.get(BROKER_ENV)
    if configured:
        configured_host, _, configured_port = configured.rpartition(":")
        yield configured_host or "localhost", int(configured_port)
        return
    binary = shutil.which("mosquitto")
    if binary is None:
        pytest.skip(f"no mosquitto binary on PATH and {BROKER_ENV} unset")
    port = free_port()
    config = tmp_path_factory.mktemp("mosquitto") / "mosquitto.conf"
    config.write_text(
        f"listener {port} 127.0.0.1\nallow_anonymous true\npersistence false\n", encoding="utf-8"
    )
    process = subprocess.Popen(  # noqa: S603
        [binary, "-c", str(config)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        wait_for_port("127.0.0.1", port)
        yield "127.0.0.1", port
    finally:
        process.terminate()
        process.wait(10)
