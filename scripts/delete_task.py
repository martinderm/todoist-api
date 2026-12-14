#!/usr/bin/env python3
"""Delete a Todoist task via DELETE /tasks/{id} (dry-run unless --yes)."""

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
    parser = CliArgumentParser(description="Delete a Todoist task (requires --yes).")
    parser.add_argument("--task-id", dest="task_id", default=None)
    parser.add_argument("--yes", action="store_true", help="Confirm destructive deletion.")
    parser.add_argument("--json", action="store_true", help="Output canonical JSON (default).")
    return parser


def main(argv: list[str] | None = None) -> int:
    def _run() -> tuple[dict[str, Any], int]:
        args = _build_parser().parse_args(argv)
        task_id = assert_server_id(args.task_id, "task_id")

        if not args.yes:
            env = make_envelope(
                action="delete_task",
                success=True,
                state="dry_run",
                message=f"Dry-run: pass --yes to delete task {task_id}.",
                data={"task_id": task_id, "deleted": False, "dry_run": True},
            )
            return env, 0

        request_json(method="DELETE", path=f"/tasks/{task_id}")
        env = make_envelope(
            action="delete_task",
            success=True,
            state="deleted",
            message=f"Deleted task {task_id}.",
            data={"task_id": task_id, "deleted": True, "dry_run": False},
        )
        return env, 0

    return run_cli("delete_task", _run)


if __name__ == "__main__":
    raise SystemExit(main())
