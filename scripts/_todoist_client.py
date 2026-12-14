"""Shared Todoist API v1 client, secrets loader, and canonical JSON envelope."""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

API_BASE = "https://api.todoist.com/api/v1"

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
_RAW_SCRIPT_ROOT = SCRIPTS_DIR.parent.parent.parent
_DEEP_SCRIPT_ROOT = (
    _RAW_SCRIPT_ROOT.parent if _RAW_SCRIPT_ROOT.name == ".agents" else _RAW_SCRIPT_ROOT
)
SKILL_ROOT = SCRIPTS_DIR.parent.parent

_BEARER_RE = re.compile(r"(Bearer\s+)[^\s\"']+", re.IGNORECASE)


class TodoistError(Exception):
    """Base error for Todoist client and CLI operations."""

    exit_code: int = 1

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class TodoistValidationError(TodoistError, ValueError):
    """Usage, argument, or local configuration error (exit code 2)."""

    exit_code: int = 2


class TodoistConfigError(TodoistValidationError):
    """Missing or invalid secrets/account configuration (exit code 2)."""


class TodoistApiError(TodoistError):
    """HTTP or transport failure from Todoist API (exit code 1)."""

    exit_code: int = 1

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        body: Any = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, details=details)
        self.status = status
        self.body = body


class CliArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that raises TodoistValidationError on invalid CLI usage."""

    def error(self, message: str) -> None:  # pragma: no cover - trivial override
        raise TodoistValidationError(f"invalid_arguments:{message}")


def _unique_paths(paths: list[pathlib.Path | str | None]) -> list[pathlib.Path]:
    seen: set[pathlib.Path] = set()
    ordered: list[pathlib.Path] = []
    for entry in paths:
        if not entry:
            continue
        resolved = pathlib.Path(entry).expanduser().resolve()
        if resolved not in seen:
            seen.add(resolved)
            ordered.append(resolved)
    return ordered


def _collect_ancestors(start_path: pathlib.Path | str | None) -> list[pathlib.Path]:
    if not start_path:
        return []
    current = pathlib.Path(start_path).expanduser().resolve()
    ancestors: list[pathlib.Path] = []
    while True:
        ancestors.append(current)
        parent = current.parent
        if parent == current:
            break
        current = parent
    return ancestors


def _looks_like_workspace_root(dir_path: pathlib.Path) -> bool:
    return any(
        (dir_path / name).exists()
        for name in ("settings.json", "AGENTS.md", ".agents", "secrets.json")
    )


def _candidate_workspace_roots() -> list[pathlib.Path]:
    env_root = os.environ.get("WORKSPACE_ROOT")
    logical_pwd = os.environ.get("PWD")
    cwd = pathlib.Path.cwd()
    argv_root = (
        pathlib.Path(sys.argv[0]).resolve().parent.parent.parent.parent
        if sys.argv and sys.argv[0]
        else None
    )
    derived: list[pathlib.Path | str | None] = [
        env_root,
        logical_pwd,
        cwd,
        argv_root,
        SKILL_ROOT,
        _DEEP_SCRIPT_ROOT,
    ]
    candidates = _unique_paths(
        derived + _collect_ancestors(cwd) + _collect_ancestors(logical_pwd)
    )
    return [c for c in candidates if _looks_like_workspace_root(c)]


def resolve_workspace_root() -> pathlib.Path:
    """Return the first detected workspace root, or SKILL_ROOT as fallback."""
    roots = _candidate_workspace_roots()
    return roots[0] if roots else SKILL_ROOT


def candidate_secrets_paths() -> list[pathlib.Path]:
    """Return ordered candidate secrets.json paths."""
    ws_candidates: list[pathlib.Path] = []
    for root in _candidate_workspace_roots():
        ws_candidates.append(root / ".agents" / "secrets.json")
        ws_candidates.append(root / "secrets.json")

    return _unique_paths(
        [
            *ws_candidates,
            REPO_ROOT / "secrets.json",
            pathlib.Path.home() / ".openclaw" / "secrets.json",
        ]
    )


def _has_todoist_credentials(document: Any) -> bool:
    if not isinstance(document, dict):
        return False
    accounts = (
        document.get("integrations", {})
        .get("todoist", {})
        .get("accounts")
    )
    return isinstance(accounts, dict) and len(accounts) > 0


def load_secrets_json(
    candidate_paths: list[pathlib.Path] | None = None,
) -> dict[str, Any]:
    """Load the first secrets.json containing Todoist credentials."""
    paths = candidate_paths if candidate_paths is not None else candidate_secrets_paths()
    tried: list[str] = []
    fallback: dict[str, Any] | None = None
    has_fallback = False

    for secrets_path in paths:
        tried.append(str(secrets_path))
        if not secrets_path.is_file():
            continue
        raw = secrets_path.read_text(encoding="utf-8")
        document = json.loads(raw)
        if not has_fallback:
            fallback = document
            has_fallback = True
        if _has_todoist_credentials(document):
            return document

    if not has_fallback or fallback is None:
        raise TodoistConfigError(f"missing_secrets_file:{'|'.join(tried)}")
    return fallback


def _resolve_account(secrets: dict[str, Any], requested_account: str | None) -> str | None:
    if requested_account:
        return requested_account
    accounts = (
        secrets.get("integrations", {})
        .get("todoist", {})
        .get("accounts")
    )
    if not isinstance(accounts, dict):
        return None
    for key in accounts:
        if key:
            return str(key)
    return None


def resolve_token(
    *,
    secrets: dict[str, Any] | None = None,
    account: str | None = None,
) -> str:
    """Resolve the Todoist API token from provided or discovered secrets."""
    doc = secrets if secrets is not None else load_secrets_json()
    resolved_account = _resolve_account(doc, account)
    if not resolved_account:
        raise TodoistConfigError("missing_account_ref")

    accounts = doc.get("integrations", {}).get("todoist", {}).get("accounts", {})
    account_cfg = accounts.get(resolved_account) if isinstance(accounts, dict) else None
    if not isinstance(account_cfg, dict):
        raise TodoistConfigError(f"missing_api_token:{resolved_account}")

    token = (
        account_cfg.get("apiToken")
        or account_cfg.get("token")
        or account_cfg.get("accessToken")
    )
    if not token or not isinstance(token, str):
        raise TodoistConfigError(f"missing_api_token:{resolved_account}")
    return token


def load_api_token(account: str | None = None) -> str:
    """Load the Todoist API token from the secrets candidate chain."""
    return resolve_token(secrets=None, account=account)


def assert_server_id(value: Any, name: str = "id") -> str:
    """Validate that an ID is non-empty and not a client-side tmp- placeholder."""
    resolved = "" if value is None else str(value).strip()
    if not resolved:
        raise TodoistValidationError(f"missing_{name}")
    if resolved.startswith("tmp-"):
        raise TodoistValidationError(f"placeholder_id_not_allowed:{name}")
    return resolved


def sanitize_text(text: str, token: str | None = None) -> str:
    """Redact Bearer tokens and explicit secret values from strings."""
    cleaned = _BEARER_RE.sub(r"\1[REDACTED]", text)
    if token:
        cleaned = cleaned.replace(token, "[REDACTED]")
    return cleaned


def sanitize_value(value: Any, token: str | None = None) -> Any:
    """Recursively redact secrets from nested dict/list/string values."""
    if isinstance(value, str):
        return sanitize_text(value, token=token)
    if isinstance(value, list):
        return [sanitize_value(item, token=token) for item in value]
    if isinstance(value, dict):
        return {
            str(k): sanitize_value(v, token=token)
            for k, v in value.items()
        }
    return value


def make_envelope(
    *,
    action: str,
    success: bool,
    state: str,
    message: str,
    data: dict[str, Any] | None = None,
    error: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the canonical Todoist CLI JSON envelope."""
    return {
        "action": action,
        "success": success,
        "state": state,
        "message": message,
        "data": data,
        "error": error,
    }


def error_envelope(
    *,
    action: str,
    error: Exception,
    token: str | None = None,
    state: str | None = None,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a canonical error envelope with secret redaction."""
    raw_msg = str(error) or "unknown_error"
    safe_msg = sanitize_text(raw_msg, token=token)
    status = getattr(error, "status", None)
    body = sanitize_value(getattr(error, "body", None), token=token)
    details = sanitize_value(getattr(error, "details", None), token=token)

    error_obj: dict[str, Any] = {
        "code": safe_msg,
        "status": status,
        "body": body,
    }
    if details is not None:
        error_obj["details"] = details

    resolved_state = state or (
        "validation_error" if isinstance(error, TodoistValidationError) else "error"
    )
    return make_envelope(
        action=action,
        success=False,
        state=resolved_state,
        message=safe_msg,
        data=sanitize_value(data, token=token),
        error=error_obj,
    )


def print_json(payload: dict[str, Any], *, stream: Any = None) -> None:
    """Write formatted JSON payload to stdout or the given stream."""
    target = stream if stream is not None else sys.stdout
    target.write(f"{json.dumps(payload, indent=2, ensure_ascii=False)}\n")


def _build_url(resource_path: str, query: dict[str, Any] | None = None) -> str:
    base = f"{API_BASE}{resource_path}"
    if not query:
        return base
    params: list[tuple[str, str]] = []
    for key, value in query.items():
        if value is None or value == "":
            continue
        if isinstance(value, bool):
            params.append((key, "true" if value else "false"))
        else:
            params.append((key, str(value)))
    if not params:
        return base
    return f"{base}?{urllib.parse.urlencode(params)}"


def _parse_response_bytes(raw: bytes) -> Any:
    if not raw:
        return None
    text = raw.decode("utf-8", errors="replace")
    if not text.strip():
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"raw": text}


def request_json(
    *,
    method: str = "GET",
    path: str,
    query: dict[str, Any] | None = None,
    body: Any = None,
    account: str | None = None,
    headers: dict[str, str] | None = None,
    secrets: dict[str, Any] | None = None,
    timeout: float = 30.0,
) -> Any:
    """Execute a Todoist REST API v1 JSON request."""
    token = resolve_token(secrets=secrets, account=account)
    url = _build_url(path, query)
    req_headers: dict[str, str] = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    if headers:
        req_headers.update(headers)

    data_bytes = (
        None
        if body is None
        else json.dumps(body, ensure_ascii=False).encode("utf-8")
    )
    req = urllib.request.Request(
        url,
        data=data_bytes,
        headers=req_headers,
        method=method.upper(),
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return _parse_response_bytes(resp.read())
    except urllib.error.HTTPError as exc:
        raw_err = exc.read() if hasattr(exc, "read") else b""
        err_body = sanitize_value(_parse_response_bytes(raw_err), token=token)
        raise TodoistApiError(
            f"http_{exc.code}",
            status=exc.code,
            body=err_body,
        ) from None
    except urllib.error.URLError as exc:
        raise TodoistApiError(
            sanitize_text(f"transport_error:{exc.reason}", token=token)
        ) from None


def todoist_sync(
    *,
    sync_token: str = "*",
    resource_types: list[str] | None = None,
    account: str | None = None,
    secrets: dict[str, Any] | None = None,
    timeout: float = 30.0,
) -> Any:
    """Execute a Todoist Sync API v1 form-urlencoded request."""
    token = resolve_token(secrets=secrets, account=account)
    types = resource_types if resource_types is not None else [
        "projects",
        "items",
        "sections",
        "labels",
    ]
    encoded = urllib.parse.urlencode(
        {
            "sync_token": sync_token,
            "resource_types": json.dumps(types),
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        f"{API_BASE}/sync",
        data=encoded,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return _parse_response_bytes(resp.read())
    except urllib.error.HTTPError as exc:
        raw_err = exc.read() if hasattr(exc, "read") else b""
        err_body = sanitize_value(_parse_response_bytes(raw_err), token=token)
        raise TodoistApiError(
            f"http_{exc.code}",
            status=exc.code,
            body=err_body,
        ) from None
    except urllib.error.URLError as exc:
        raise TodoistApiError(
            sanitize_text(f"transport_error:{exc.reason}", token=token)
        ) from None


def parse_labels(raw: str | list[str] | None) -> list[str] | None:
    """Normalize comma-separated or list labels into a list of non-empty strings."""
    if raw is None:
        return None
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if str(item).strip()]
    return [part.strip() for part in str(raw).split(",") if part.strip()]


def run_cli(action: str, fn: Any) -> int:
    """Run a CLI handler, emitting canonical JSON envelope and returning exit code."""
    try:
        envelope, exit_code = fn()
        target = sys.stdout if exit_code == 0 else sys.stderr
        if envelope.get("success") is False and exit_code == 0:
            target = sys.stderr
        print_json(envelope, stream=target)
        return exit_code
    except TodoistValidationError as exc:
        print_json(error_envelope(action=action, error=exc), stream=sys.stderr)
        return 2
    except TodoistError as exc:
        print_json(error_envelope(action=action, error=exc), stream=sys.stderr)
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001
        print_json(error_envelope(action=action, error=exc), stream=sys.stderr)
        return 1
