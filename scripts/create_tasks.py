#!/usr/bin/env python3
"""Batch-create Todoist tasks sequentially from JSON file or stdin."""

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
    TodoistError,
    TodoistValidationError,
    assert_server_id,
    error_envelope,
    make_envelope,
    parse_labels,
    print_json,
    request_json,
    sanitize_text,
    sanitize_value,
)


def parse_tasks_payload(raw: str) -> list[dict[str, Any]]:
    """Parse and validate a JSON array of task definitions."""
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise TodoistValidationError(f"invalid_json:{exc.msg}") from None

    if not isinstance(parsed, list):
        raise TodoistValidationError("batch_payload_must_be_array")
    if len(parsed) == 0:
        raise TodoistValidationError("batch_empty")

    for index, entry in enumerate(parsed):
        content = entry.get("content") if isinstance(entry, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise TodoistValidationError(f"batch_entry_invalid:{index}:missing_content")

    return parsed


def build_task_body(entry: dict[str, Any]) -> dict[str, Any]:
    """Build a Todoist API v1 top-level task payload from a batch entry."""
    body: dict[str, Any] = {"content": entry["content"]}

    if entry.get("description"):
        body["description"] = entry["description"]
    if entry.get("project_id"):
        body["project_id"] = assert_server_id(entry["project_id"], "project_id")
    if entry.get("section_id"):
        body["section_id"] = assert_server_id(entry["section_id"], "section_id")
    if entry.get("parent_id"):
        body["parent_id"] = assert_server_id(entry["parent_id"], "parent_id")
    if entry.get("priority") is not None:
        body["priority"] = entry["priority"]
    if entry.get("due_string"):
        body["due_string"] = entry["due_string"]
    if entry.get("due_date"):
        body["due_date"] = entry["due_date"]
    if entry.get("due_lang"):
        body["due_lang"] = entry["due_lang"]
    if entry.get("deadline_date"):
        body["deadline_date"] = entry["deadline_date"]
    if entry.get("labels") is not None:
        body["labels"] = parse_labels(entry["labels"])

    return body


def create_tasks(
    entries: list[dict[str, Any]],
    *,
    secrets: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create tasks sequentially, collecting per-index successes and failures."""
    results: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    created = 0

    for index, entry in enumerate(entries):
        try:
            task = request_json(
                method="POST",
                path="/tasks",
                body=build_task_body(entry),
                secrets=secrets,
            )
            created += 1
            results.append({"index": index, "ok": True, "task": task})
        except Exception as exc:  # noqa: BLE001
            raw_err = str(exc) or "unknown_error"
            failure = {
                "index": index,
                "ok": False,
                "error": sanitize_text(raw_err),
                "status": getattr(exc, "status", None),
                "body": sanitize_value(getattr(exc, "body", None)),
            }
            results.append(failure)
            failed.append(failure)

    return {
        "total": len(entries),
        "created": created,
        "failed_count": len(failed),
        "results": results,
        "failed": failed,
    }


def _read_batch_source(file_path: str | None, use_stdin: bool) -> str:
    if file_path and use_stdin:
        raise TodoistValidationError("batch_source_conflict")
    if not file_path and not use_stdin:
        raise TodoistValidationError("missing_batch_source")

    if file_path:
        path_obj = pathlib.Path(file_path)
        if not path_obj.exists():
            raise TodoistValidationError("batch_file_not_found")
        if path_obj.is_dir():
            raise TodoistValidationError("batch_file_unreadable")
        return path_obj.read_text(encoding="utf-8")

    return sys.stdin.read()


def _build_parser() -> CliArgumentParser:
    parser = CliArgumentParser(description="Batch-create Todoist tasks.")
    parser.add_argument("--file", default=None)
    parser.add_argument("--stdin", action="store_true")
    parser.add_argument("--json", action="store_true", help="Output canonical JSON (default).")
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        args = _build_parser().parse_args(argv)
        raw = _read_batch_source(args.file, args.stdin)
        entries = parse_tasks_payload(raw)
        summary = create_tasks(entries)
        success = summary["created"] > 0
        if summary["failed_count"] == 0:
            state = "created"
            msg = f"Created {summary['created']} task(s)."
        elif success:
            state = "partial_success"
            msg = (
                f"Created {summary['created']} of {summary['total']} task(s) "
                f"({summary['failed_count']} failed)."
            )
        else:
            state = "failed"
            msg = f"Failed to create all {summary['total']} task(s)."

        env = make_envelope(
            action="create_tasks",
            success=success,
            state=state,
            message=msg,
            data=summary,
            error=None if success else {"code": "batch_all_failed", "status": None, "body": None},
        )
        print_json(env, stream=sys.stdout)
        return 0 if success else 1
    except TodoistValidationError as exc:
        print_json(error_envelope(action="create_tasks", error=exc), stream=sys.stderr)
        return 2
    except TodoistError as exc:
        print_json(error_envelope(action="create_tasks", error=exc), stream=sys.stderr)
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001
        print_json(error_envelope(action="create_tasks", error=exc), stream=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
