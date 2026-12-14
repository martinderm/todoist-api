#!/usr/bin/env python3
"""List Todoist projects via REST API v1."""

from __future__ import annotations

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
    request_json,
    run_cli,
)


def _build_parser() -> CliArgumentParser:
    parser = CliArgumentParser(description="List Todoist projects.")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--cursor", default=None)
    parser.add_argument("--folder-id", dest="folder_id", default=None)
    parser.add_argument("--workspace-id", dest="workspace_id", default=None)
    parser.add_argument("--json", action="store_true", help="Output canonical JSON (default).")
    return parser


def main(argv: list[str] | None = None) -> int:
    def _run() -> tuple[dict[str, Any], int]:
        args = _build_parser().parse_args(argv)
        if args.limit < 1 or args.limit > 200:
            raise TodoistValidationError("limit_must_be_between_1_and_200")

        query: dict[str, Any] = {"limit": args.limit}
        if args.cursor:
            query["cursor"] = args.cursor
        if args.folder_id:
            query["folder_id"] = args.folder_id
        if args.workspace_id:
            query["workspace_id"] = args.workspace_id

        data = request_json(method="GET", path="/projects", query=query)
        projects = data.get("results", []) if isinstance(data, dict) else []
        next_cursor = data.get("next_cursor") if isinstance(data, dict) else None

        env = make_envelope(
            action="list_projects",
            success=True,
            state="listed",
            message=f"Listed {len(projects)} project(s).",
            data={
                "query": query,
                "count": len(projects),
                "next_cursor": next_cursor,
                "projects": projects,
            },
        )
        return env, 0

    return run_cli("list_projects", _run)


if __name__ == "__main__":
    raise SystemExit(main())
