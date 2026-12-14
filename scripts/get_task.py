#!/usr/bin/env python3
"""Fetch a single Todoist task by ID."""

from __future__ import annotations

import pathlib
import sys
from typing import Any

_SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from _todoist_client import (  # noqa: E402
    CliArgumentParser,
    assert_server_id,
    make_envelope,
    request_json,
    run_cli,
)


def _build_parser() -> CliArgumentParser:
    parser = CliArgumentParser(description="Get a single Todoist task.")
    parser.add_argument("task_id_pos", nargs="?", default=None, help="Task ID (positional).")
    parser.add_argument("--task-id", dest="task_id", default=None, help="Task ID.")
    parser.add_argument("--json", action="store_true", help="Output canonical JSON (default).")
    return parser


def main(argv: list[str] | None = None) -> int:
    def _run() -> tuple[dict[str, Any], int]:
        args = _build_parser().parse_args(argv)
        task_id = assert_server_id(args.task_id or args.task_id_pos, "task_id")
        task = request_json(method="GET", path=f"/tasks/{task_id}")
        env = make_envelope(
            action="get_task",
            success=True,
            state="fetched",
            message=f"Fetched task {task_id}.",
            data={"task": task},
        )
        return env, 0

    return run_cli("get_task", _run)


if __name__ == "__main__":
    raise SystemExit(main())
