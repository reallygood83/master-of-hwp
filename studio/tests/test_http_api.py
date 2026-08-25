"""Integration tests for the Studio HTTP API endpoints.

Starts the HTTP server on an ephemeral port and exercises each
endpoint via http.client. Uses the real `master_of_hwp` Core API
against bundled sample files.
"""

from __future__ import annotations

import http.client
import json
import threading
from pathlib import Path

import pytest
from master_of_hwp_studio.server import run as run_studio_server

SAMPLES_DIR = Path(__file__).resolve().parents[2] / "samples" / "public-official"
HWPX_SAMPLE = SAMPLES_DIR / "table-vpos-01.hwpx"
TEST_TOKEN = "test-session-token"


def _post_json(
    host: str,
    port: int,
    path: str,
    body: dict[str, object],
    *,
    token: str | None = TEST_TOKEN,
    origin: str | None = None,
) -> tuple[int, dict[str, object]]:
    conn = http.client.HTTPConnection(host, port, timeout=5)
    payload = json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["X-Mohwp-Token"] = token
    if origin is not None:
        headers["Origin"] = origin
    conn.request("POST", path, body=payload, headers=headers)
    response = conn.getresponse()
    status = response.status
    data = response.read().decode("utf-8")
    conn.close()
    return status, dict(json.loads(data))


def _get_json(
    host: str,
    port: int,
    path: str,
    *,
    token: str | None = TEST_TOKEN,
) -> tuple[int, dict[str, object]]:
    conn = http.client.HTTPConnection(host, port, timeout=5)
    headers = {"X-Mohwp-Token": token} if token is not None else {}
    conn.request("GET", path, headers=headers)
    response = conn.getresponse()
    status = response.status
    data = response.read().decode("utf-8")
    conn.close()
    return status, dict(json.loads(data))


@pytest.fixture
def studio_server() -> tuple[str, int]:
    """Start a Studio HTTP server on an ephemeral port for one test."""
    server = run_studio_server("127.0.0.1", 0, auth_token=TEST_TOKEN)
    host, port = server.server_address[:2]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield str(host), int(port)
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_status_returns_ok(studio_server: tuple[str, int]) -> None:
    host, port = studio_server
    status, payload = _get_json(host, port, "/api/status")
    assert status == 200
    assert payload["ok"] is True
    data = payload["data"]
    assert isinstance(data, dict)
    assert data["integration"]["data"]["ready"] is True


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_browse_lists_sample_directory(studio_server: tuple[str, int]) -> None:
    host, port = studio_server
    _, payload = _post_json(host, port, "/api/browse", {"path": str(SAMPLES_DIR)})
    assert payload["ok"] is True
    entries = payload["data"]["entries"]
    names = [entry["name"] for entry in entries]
    assert HWPX_SAMPLE.name in names


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_open_then_structure(studio_server: tuple[str, int]) -> None:
    host, port = studio_server
    _, open_resp = _post_json(host, port, "/api/open", {"path": str(HWPX_SAMPLE)})
    assert open_resp["ok"] is True
    document_id = open_resp["data"]["document_id"]
    assert isinstance(document_id, str)
    _, structure = _post_json(host, port, "/api/structure", {"document_id": document_id})
    assert structure["ok"] is True
    data = structure["data"]
    assert data["sections_count"] == 1
    assert data["paragraph_count"] > 0
    assert data["table_count"] >= 1


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_open_rejects_missing_path(studio_server: tuple[str, int]) -> None:
    host, port = studio_server
    _, resp = _post_json(host, port, "/api/open", {"path": ""})
    assert resp["ok"] is False


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_structure_rejects_unknown_document_id(studio_server: tuple[str, int]) -> None:
    host, port = studio_server
    _, resp = _post_json(host, port, "/api/structure", {"document_id": "bogus"})
    assert resp["ok"] is False


# ---------- auth: session token + origin gate --------------------------------


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_rejects_missing_token(studio_server: tuple[str, int]) -> None:
    host, port = studio_server
    status, resp = _post_json(host, port, "/api/browse", {"path": str(SAMPLES_DIR)}, token=None)
    assert status == 401
    assert resp["ok"] is False
    assert resp["error_code"] == "unauthorized"


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_rejects_wrong_token(studio_server: tuple[str, int]) -> None:
    host, port = studio_server
    status, resp = _post_json(
        host, port, "/api/browse", {"path": str(SAMPLES_DIR)}, token="wrong-token"
    )
    assert status == 401
    assert resp["ok"] is False


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_status_requires_token(studio_server: tuple[str, int]) -> None:
    host, port = studio_server
    status, resp = _get_json(host, port, "/api/status", token=None)
    assert status == 401
    assert resp["ok"] is False


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_rejects_cross_site_origin_even_with_token(
    studio_server: tuple[str, int],
) -> None:
    """A request from a non-loopback web origin must be rejected even if
    it somehow carries a valid token (defense in depth against CSRF)."""
    host, port = studio_server
    status, resp = _post_json(
        host,
        port,
        "/api/browse",
        {"path": str(SAMPLES_DIR)},
        origin="https://evil.example.com",
    )
    assert status == 403
    assert resp["ok"] is False
    assert resp["error_code"] == "forbidden_origin"


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_allows_loopback_origin_with_token(studio_server: tuple[str, int]) -> None:
    host, port = studio_server
    status, resp = _post_json(
        host,
        port,
        "/api/browse",
        {"path": str(SAMPLES_DIR)},
        origin=f"http://127.0.0.1:{port}",
    )
    assert status == 200
    assert resp["ok"] is True


def test_static_index_served_without_token(studio_server: tuple[str, int]) -> None:
    """The web app itself must load without a token — the page then reads
    the token from the URL query and authenticates its API calls."""
    host, port = studio_server
    conn = http.client.HTTPConnection(host, port, timeout=5)
    conn.request("GET", "/")
    response = conn.getresponse()
    body = response.read()
    conn.close()
    assert response.status == 200
    assert b"<!" in body or b"<html" in body


def test_api_key_helper_strips_and_rejects_non_strings() -> None:
    from master_of_hwp_studio.server import _api_key_from

    assert _api_key_from({"api_key": "  sk-test  "}) == "sk-test"
    assert _api_key_from({"api_key": "   "}) is None
    assert _api_key_from({"api_key": 123}) is None
    assert _api_key_from({}) is None


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_status_reports_byok_support(studio_server: tuple[str, int]) -> None:
    host, port = studio_server
    _, payload = _get_json(host, port, "/api/status")
    assert payload["ok"] is True
    assert payload["data"]["byok"] is True


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_ai_preview_accepts_api_key_without_echoing_it(
    studio_server: tuple[str, int],
) -> None:
    """A user-supplied (BYOK) key must be accepted and never echoed back.

    With a bogus key (or the SDK not installed) the server falls back to
    the deterministic rule-based edit, so the request still succeeds.
    """
    host, port = studio_server
    _, resp = _post_json(
        host,
        port,
        "/api/ai/preview",
        {
            "provider": "claude",
            "api_key": "sk-bogus-test-key-1234",
            "instruction": "격식체로 바꿔줘",
            "task_type": "rewrite",
            "original": "테스트 문장입니다.",
        },
    )
    assert resp["ok"] is True
    assert "sk-bogus-test-key-1234" not in json.dumps(resp)


@pytest.mark.skipif(not HWPX_SAMPLE.exists(), reason="HWPX sample missing")
def test_api_save_writes_file(studio_server: tuple[str, int], tmp_path: Path) -> None:
    host, port = studio_server
    _, open_resp = _post_json(host, port, "/api/open", {"path": str(HWPX_SAMPLE)})
    document_id = open_resp["data"]["document_id"]
    output = tmp_path / "saved.hwpx"
    _, resp = _post_json(
        host,
        port,
        "/api/save",
        {"document_id": document_id, "path": str(output)},
    )
    assert resp["ok"] is True
    assert output.exists()
    assert output.stat().st_size > 0
