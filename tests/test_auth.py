"""API-key authentication tests (AUDIT #20)."""

from __future__ import annotations

from typing import Any

import pytest

import config

PROTECTED_GET = ["/education/", "/model-info/", "/abandoned-calls/"]


def test_health_is_always_open(client: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.API_KEY_ENV_VAR, "top-secret")
    resp = client.get("/health/")
    assert resp.status_code == 200


def test_health_open_even_with_wrong_key(client: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.API_KEY_ENV_VAR, "top-secret")
    resp = client.get("/health/", headers={config.API_KEY_HEADER: "wrong"})
    assert resp.status_code == 200


def test_blank_key_keeps_api_open(client: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.API_KEY_ENV_VAR, "   ")
    resp = client.get("/model-info/")
    assert resp.status_code == 200


def test_whitespace_only_header_is_rejected(client: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.API_KEY_ENV_VAR, "top-secret")
    resp = client.get("/model-info/", headers={config.API_KEY_HEADER: "   "})
    assert resp.status_code == 401


def test_empty_header_is_rejected(client: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.API_KEY_ENV_VAR, "top-secret")
    resp = client.get("/model-info/", headers={config.API_KEY_HEADER: ""})
    assert resp.status_code == 401


def test_configured_key_and_header_are_trimmed(
    client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(config.API_KEY_ENV_VAR, " top-secret ")
    resp = client.get("/model-info/", headers={config.API_KEY_HEADER: "top-secret"})
    assert resp.status_code == 200


@pytest.mark.parametrize("path", PROTECTED_GET)
def test_protected_routes_require_key(
    client: Any, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    monkeypatch.setenv(config.API_KEY_ENV_VAR, "top-secret")
    resp = client.get(path)
    assert resp.status_code == 401
    assert resp.headers.get("www-authenticate") == "ApiKey"


@pytest.mark.parametrize("path", PROTECTED_GET)
def test_protected_routes_reject_wrong_key(
    client: Any, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    monkeypatch.setenv(config.API_KEY_ENV_VAR, "top-secret")
    resp = client.get(path, headers={config.API_KEY_HEADER: "wrong"})
    assert resp.status_code == 401


@pytest.mark.parametrize("path", PROTECTED_GET)
def test_protected_routes_accept_correct_key(
    client: Any, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    monkeypatch.setenv(config.API_KEY_ENV_VAR, "top-secret")
    resp = client.get(path, headers={config.API_KEY_HEADER: "top-secret"})
    assert resp.status_code == 200


def test_detect_scam_and_save_call_require_key(
    client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(config.API_KEY_ENV_VAR, "top-secret")
    detect = client.post("/detect-scam/", json={"call_id": "c1", "base64": "eA=="})
    assert detect.status_code == 401
    save = client.post("/save-call/", json={"call_id": "missing"})
    assert save.status_code == 401
    detect_ok = client.post(
        "/detect-scam/",
        json={"call_id": "c1", "base64": "eA=="},
        headers={config.API_KEY_HEADER: "top-secret"},
    )
    assert detect_ok.status_code != 401
    save_ok = client.post(
        "/save-call/",
        json={"call_id": "missing"},
        headers={config.API_KEY_HEADER: "top-secret"},
    )
    assert save_ok.status_code == 404  # passed auth; reached the handler
