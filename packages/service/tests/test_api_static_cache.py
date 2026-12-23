"""Static UI serving: gzip for text files and long-lived caching for hashed assets."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ovenbird.api.app import create_app
from ovenbird.config import Settings
from ovenbird.runtime import Runtime
from ovenbird.testing import FakeClock

BIG_JS = "export const answer = 42;\n" * 200
IMMUTABLE = "public, max-age=31536000, immutable"


@pytest.fixture
def client(tmp_path: Path, make_settings: Callable[..., Settings]) -> Iterator[TestClient]:
    """Yield a client over an app that serves a small built UI."""
    ui = tmp_path / "ui"
    (ui / "assets").mkdir(parents=True)
    (ui / "index.html").write_text("<!doctype html>" + "<p>x</p>" * 300, encoding="utf-8")
    (ui / "assets" / "app-3f2a9c.js").write_text(BIG_JS, encoding="utf-8")
    (ui / "assets" / "tiny-1a2b3c.css").write_text("a{color:red}", encoding="utf-8")
    (ui / "favicon.svg").write_text("<svg>" + "<g/>" * 400 + "</svg>", encoding="utf-8")
    app = create_app(Runtime(clock=FakeClock()), make_settings(ui_dir=ui))
    with TestClient(app) as test_client:
        yield test_client


def test_hashed_assets_are_immutable(client: TestClient) -> None:
    """Files under ``assets/`` are cached for a year."""
    response = client.get("/assets/app-3f2a9c.js")
    assert response.headers["cache-control"] == IMMUTABLE
    assert response.text == BIG_JS


def test_index_and_routes_are_not_cached(client: TestClient) -> None:
    """``index.html`` and the client-side route fallback stay ``no-cache``."""
    assert client.get("/index.html").headers["cache-control"] == "no-cache"
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.get("/status").headers["cache-control"] == "no-cache"


def test_other_files_are_not_immutable(client: TestClient) -> None:
    """Unhashed files outside ``assets/`` get no immutable header."""
    assert "immutable" not in client.get("/favicon.svg").headers.get("cache-control", "")


def test_text_files_are_gzipped_from_one_kilobyte(client: TestClient) -> None:
    """JS, HTML and SVG of 1 kB or more are gzip-encoded; tiny files are not."""
    for path in ("/assets/app-3f2a9c.js", "/", "/favicon.svg"):
        assert client.get(path).headers["content-encoding"] == "gzip", path
    assert "content-encoding" not in client.get("/assets/tiny-1a2b3c.css").headers
    identity = client.get("/assets/app-3f2a9c.js", headers={"Accept-Encoding": "identity"})
    assert "content-encoding" not in identity.headers
