#!/usr/bin/env python3
"""Create a Todoist task via Quick Add (POST /tasks/quick)."""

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


def _parse_bool(value: str | None, field: str) -> bool | None:
    if value is None:
        return None
    if value == "true":
        return True
    if value == "false":
        return False
    raise TodoistValidationError(f"{field}_must_be_true_or_false")


def _build_parser() -> CliArgumentParser:
    parser = CliArgumentParser(description="Quick-add a Todoist task.")
    parser.add_argument("--text", default=None)
    parser.add_argument("--note", default=None)
    parser.add_argument("--auto-reminder", dest="auto_reminder", default=None)
    parser.add_argument("--parse-labels", dest="parse_labels", default="true")
    parser.add_argument("--json", action="store_true", help="Output canonical JSON (default).")
    return parser


def main(argv: list[str] | None = None) -> int:
    def _run() -> tuple[dict[str, Any], int]:
        args = _build_parser().parse_args(argv)
        if not args.text or not str(args.text).strip():
            raise TodoistValidationError("missing_text")

        body: dict[str, Any] = {
            "text": args.text,
            "parse_labels": _parse_bool(args.parse_labels, "parse_labels"),
        }
        if args.note is not None:
            body["note"] = args.note
        auto_reminder = _parse_bool(args.auto_reminder, "auto_reminder")
        if auto_reminder is not None:
            body["auto_reminder"] = auto_reminder

        task = request_json(method="POST", path="/tasks/quick", body=body)
        env = make_envelope(
            action="quick_add_task",
            success=True,
            state="created",
            message="Quick-add task created.",
            data={"task": task},
        )
        return env, 0

    return run_cli("quick_add_task", _run)


if __name__ == "__main__":
    raise SystemExit(main())
