#!/usr/bin/env python3
"""Run a Todoist Sync API v1 request (POST /sync)."""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Any

_SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from _todoist_client import (  # noqa: E402
    CliArgumentParser,
    TodoistValidationError,
    make_envelope,
    run_cli,
    todoist_sync,
)

DEFAULT_RESOURCES = ["projects", "items", "sections", "labels"]


def _parse_resources(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return list(DEFAULT_RESOURCES)
    normalized = raw.strip()
    if normalized.startswith("["):
        try:
            parsed = json.loads(normalized)
        except json.JSONDecodeError as exc:
            raise TodoistValidationError(f"invalid_resources_json:{exc.msg}") from None
        if not isinstance(parsed, list):
            raise TodoistValidationError("resources_must_be_list")
        return [str(item) for item in parsed]
    return [part.strip() for part in normalized.split(",") if part.strip()]


def _build_parser() -> CliArgumentParser:
    parser = CliArgumentParser(description="Sync Todoist resources via /sync.")
    parser.add_argument("--sync-token", dest="sync_token", default="*")
    parser.add_argument("--resources", default=None)
    parser.add_argument("--json", action="store_true", help="Output canonical JSON (default).")
    return parser


def main(argv: list[str] | None = None) -> int:
    def _run() -> tuple[dict[str, Any], int]:
        args = _build_parser().parse_args(argv)
        resource_types = _parse_resources(args.resources)
        data = todoist_sync(sync_token=args.sync_token, resource_types=resource_types)
        sync_token = data.get("sync_token") if isinstance(data, dict) else None
        full_sync = data.get("full_sync") if isinstance(data, dict) else None
        resource_keys = (
            [k for k in data.keys() if k != "sync_token"]
            if isinstance(data, dict)
            else []
        )

        env = make_envelope(
            action="sync_resources",
            success=True,
            state="synced",
            message="Sync completed.",
            data={
                "requested": {
                    "sync_token": args.sync_token,
                    "resource_types": resource_types,
                },
                "sync_token": sync_token,
                "full_sync": full_sync,
                "resource_keys": resource_keys,
                "sync_data": data,
            },
        )
        return env, 0

    return run_cli("sync_resources", _run)


if __name__ == "__main__":
    raise SystemExit(main())
