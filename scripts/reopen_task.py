#!/usr/bin/env python3
"""Reopen a Todoist task via POST /tasks/{id}/reopen."""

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
    parser = CliArgumentParser(description="Reopen a Todoist task.")
    parser.add_argument("--task-id", dest="task_id", default=None)
    parser.add_argument("--json", action="store_true", help="Output canonical JSON (default).")
    return parser


def main(argv: list[str] | None = None) -> int:
    def _run() -> tuple[dict[str, Any], int]:
        args = _build_parser().parse_args(argv)
        task_id = assert_server_id(args.task_id, "task_id")
        request_json(method="POST", path=f"/tasks/{task_id}/reopen")
        env = make_envelope(
            action="reopen_task",
            success=True,
            state="reopened",
            message=f"Reopened task {task_id}.",
            data={"task_id": task_id},
        )
        return env, 0

    return run_cli("reopen_task", _run)


if __name__ == "__main__":
    raise SystemExit(main())
