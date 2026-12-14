#!/usr/bin/env python3
"""Create a single Todoist task via REST API v1 (top-level v1 payload fields)."""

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
    assert_server_id,
    make_envelope,
    parse_labels,
    request_json,
    run_cli,
)


def _build_parser() -> CliArgumentParser:
    parser = CliArgumentParser(description="Create a Todoist task.")
    parser.add_argument("--content", default=None)
    parser.add_argument("--description", default=None)
    parser.add_argument("--project-id", dest="project_id", default=None)
    parser.add_argument("--section-id", dest="section_id", default=None)
    parser.add_argument("--parent-id", dest="parent_id", default=None)
    parser.add_argument("--priority", type=int, default=None)
    parser.add_argument("--due-string", dest="due_string", default=None)
    parser.add_argument("--due-date", dest="due_date", default=None)
    parser.add_argument("--due-lang", dest="due_lang", default=None)
    parser.add_argument("--deadline-date", dest="deadline_date", default=None)
    parser.add_argument("--labels", default=None, help="Comma-separated label names.")
    parser.add_argument("--json", action="store_true", help="Output canonical JSON (default).")
    return parser


def main(argv: list[str] | None = None) -> int:
    def _run() -> tuple[dict[str, Any], int]:
        args = _build_parser().parse_args(argv)
        if not args.content or not str(args.content).strip():
            raise TodoistValidationError("missing_content")

        body: dict[str, Any] = {"content": args.content}
        if args.description is not None:
            body["description"] = args.description
        if args.project_id:
            body["project_id"] = assert_server_id(args.project_id, "project_id")
        if args.section_id:
            body["section_id"] = assert_server_id(args.section_id, "section_id")
        if args.parent_id:
            body["parent_id"] = assert_server_id(args.parent_id, "parent_id")
        if args.priority is not None:
            body["priority"] = args.priority
        if args.due_string:
            body["due_string"] = args.due_string
        if args.due_date:
            body["due_date"] = args.due_date
        if args.due_lang:
            body["due_lang"] = args.due_lang
        if args.deadline_date:
            body["deadline_date"] = args.deadline_date
        labels = parse_labels(args.labels)
        if labels is not None:
            body["labels"] = labels

        task = request_json(method="POST", path="/tasks", body=body)
        env = make_envelope(
            action="create_task",
            success=True,
            state="created",
            message="Task created.",
            data={"task": task},
        )
        return env, 0

    return run_cli("create_task", _run)


if __name__ == "__main__":
    raise SystemExit(main())
