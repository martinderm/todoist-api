#!/usr/bin/env python3
"""List Todoist tasks via REST API v1 with optional --all pagination and --compact projection."""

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

COMPACT_FIELDS = (
    "id",
    "content",
    "project_id",
    "section_id",
    "parent_id",
    "due",
    "deadline",
    "priority",
    "labels",
)


def _compact_task(task: dict[str, Any]) -> dict[str, Any]:
    return {field: task.get(field) for field in COMPACT_FIELDS}


def _build_parser() -> CliArgumentParser:
    parser = CliArgumentParser(description="List Todoist tasks.")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--cursor", default=None)
    parser.add_argument("--project-id", dest="project_id", default=None)
    parser.add_argument("--section-id", dest="section_id", default=None)
    parser.add_argument("--label", default=None)
    parser.add_argument("--filter", default=None)
    parser.add_argument("--ids", default=None)
    parser.add_argument("--all", action="store_true", help="Auto-paginate until next_cursor is exhausted.")
    parser.add_argument("--compact", action="store_true", help="Return projected task fields only.")
    parser.add_argument("--json", action="store_true", help="Output canonical JSON (default).")
    return parser


def main(argv: list[str] | None = None) -> int:
    def _run() -> tuple[dict[str, Any], int]:
        args = _build_parser().parse_args(argv)
        if args.limit < 1 or args.limit > 200:
            raise TodoistValidationError("limit_must_be_between_1_and_200")

        base_query: dict[str, Any] = {"limit": args.limit}
        for key in ("project_id", "section_id", "label", "filter", "ids"):
            val = getattr(args, key)
            if val:
                base_query[key] = val

        tasks: list[dict[str, Any]] = []
        cursor = args.cursor
        next_cursor: str | None = None

        while True:
            page_query = dict(base_query)
            if cursor:
                page_query["cursor"] = cursor
            data = request_json(method="GET", path="/tasks", query=page_query)
            page_results = data.get("results", []) if isinstance(data, dict) else []
            if isinstance(page_results, list):
                tasks.extend(page_results)
            next_cursor = data.get("next_cursor") if isinstance(data, dict) else None
            if not args.all or not next_cursor:
                break
            cursor = next_cursor

        if args.compact:
            tasks = [_compact_task(item) for item in tasks if isinstance(item, dict)]

        env = make_envelope(
            action="list_tasks",
            success=True,
            state="listed",
            message=f"Listed {len(tasks)} task(s).",
            data={
                "query": base_query,
                "count": len(tasks),
                "next_cursor": next_cursor,
                "tasks": tasks,
            },
        )
        return env, 0

    return run_cli("list_tasks", _run)


if __name__ == "__main__":
    raise SystemExit(main())
