#!/usr/bin/env python3
"""CRUD CLI for Todoist comments via REST API v1."""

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
    request_json,
    run_cli,
)


def _strip_single_trailing_newline(text: str) -> str:
    if text.endswith("\r\n"):
        return text[:-2]
    if text.endswith("\n"):
        return text[:-1]
    return text


def _read_content(content: str | None, content_file: str | None) -> str:
    if content is not None and content_file is not None:
        raise TodoistValidationError("content_source_conflict")
    if content is None and content_file is None:
        raise TodoistValidationError("missing_content")

    if content is not None:
        resolved = _strip_single_trailing_newline(content)
    elif content_file == "-":
        resolved = _strip_single_trailing_newline(sys.stdin.read())
    else:
        path_obj = pathlib.Path(content_file)  # type: ignore[arg-type]
        if not path_obj.is_file():
            raise TodoistValidationError("content_file_not_found")
        resolved = _strip_single_trailing_newline(path_obj.read_text(encoding="utf-8"))

    if not resolved.strip():
        raise TodoistValidationError("missing_content")
    return resolved


def _list_comments_pages(
    *,
    task_id: str | None = None,
    project_id: str | None = None,
    limit: int = 50,
    cursor: str | None = None,
    fetch_all: bool = False,
) -> tuple[list[dict[str, Any]], str | None]:
    base_query: dict[str, Any] = {"limit": limit}
    if task_id:
        base_query["task_id"] = task_id
    if project_id:
        base_query["project_id"] = project_id

    comments_list: list[dict[str, Any]] = []
    cur = cursor
    next_cursor: str | None = None

    while True:
        query = dict(base_query)
        if cur:
            query["cursor"] = cur
        data = request_json(method="GET", path="/comments", query=query)
        results = data.get("results", []) if isinstance(data, dict) else []
        if isinstance(results, list):
            comments_list.extend(results)
        next_cursor = data.get("next_cursor") if isinstance(data, dict) else None
        if not fetch_all or not next_cursor:
            break
        cur = next_cursor

    return comments_list, next_cursor


def _handle_add(args: Any) -> tuple[dict[str, Any], int]:
    task_id = assert_server_id(args.task_id, "task_id")
    content = _read_content(args.content, args.content_file)

    if args.upsert:
        if not args.marker:
            raise TodoistValidationError("missing_marker_for_upsert")
        existing, _ = _list_comments_pages(task_id=task_id, limit=200, fetch_all=True)
        matches = [
            item
            for item in existing
            if isinstance(item, dict)
            and isinstance(item.get("content"), str)
            and item["content"].startswith(args.marker)
        ]
        if len(matches) > 1:
            matching_ids = [str(item.get("id")) for item in matches]
            raise TodoistValidationError(
                f"marker_ambiguous:{','.join(matching_ids)}",
                details={"matching_ids": matching_ids, "marker": args.marker},
            )
        if len(matches) == 1:
            comment_id = assert_server_id(matches[0].get("id"), "comment_id")
            updated = request_json(
                method="POST",
                path=f"/comments/{comment_id}",
                body={"content": content},
            )
            env = make_envelope(
                action="comments.add",
                success=True,
                state="updated",
                message=f"Updated comment {comment_id} via upsert.",
                data={"comment": updated, "upserted": True, "created": False},
            )
            return env, 0

    created = request_json(
        method="POST",
        path="/comments",
        body={"task_id": task_id, "content": content},
    )
    env = make_envelope(
        action="comments.add",
        success=True,
        state="created",
        message="Comment created.",
        data={"comment": created, "upserted": bool(args.upsert), "created": True},
    )
    return env, 0


def _handle_update(args: Any) -> tuple[dict[str, Any], int]:
    comment_id = assert_server_id(args.comment_id, "comment_id")
    content = _read_content(args.content, args.content_file)
    updated = request_json(
        method="POST",
        path=f"/comments/{comment_id}",
        body={"content": content},
    )
    env = make_envelope(
        action="comments.update",
        success=True,
        state="updated",
        message=f"Updated comment {comment_id}.",
        data={"comment": updated},
    )
    return env, 0


def _handle_delete(args: Any) -> tuple[dict[str, Any], int]:
    comment_id = assert_server_id(args.comment_id, "comment_id")
    if not args.yes:
        env = make_envelope(
            action="comments.delete",
            success=True,
            state="dry_run",
            message=f"Dry-run: pass --yes to delete comment {comment_id}.",
            data={"comment_id": comment_id, "deleted": False, "dry_run": True},
        )
        return env, 0

    request_json(method="DELETE", path=f"/comments/{comment_id}")
    env = make_envelope(
        action="comments.delete",
        success=True,
        state="deleted",
        message=f"Deleted comment {comment_id}.",
        data={"comment_id": comment_id, "deleted": True, "dry_run": False},
    )
    return env, 0


def _handle_list(args: Any) -> tuple[dict[str, Any], int]:
    if args.limit < 1 or args.limit > 200:
        raise TodoistValidationError("limit_must_be_between_1_and_200")
    if not args.task_id and not args.project_id:
        raise TodoistValidationError("missing_task_or_project_id")
    if args.task_id and args.project_id:
        raise TodoistValidationError("task_and_project_id_conflict")

    task_id = assert_server_id(args.task_id, "task_id") if args.task_id else None
    project_id = assert_server_id(args.project_id, "project_id") if args.project_id else None
    items, next_cursor = _list_comments_pages(
        task_id=task_id,
        project_id=project_id,
        limit=args.limit,
        cursor=args.cursor,
        fetch_all=args.all,
    )
    env = make_envelope(
        action="comments.list",
        success=True,
        state="listed",
        message=f"Listed {len(items)} comment(s).",
        data={
            "count": len(items),
            "next_cursor": next_cursor,
            "comments": items,
        },
    )
    return env, 0


def _build_parser() -> CliArgumentParser:
    parser = CliArgumentParser(description="Manage Todoist comments.")
    subparsers = parser.add_subparsers(dest="subcommand")

    p_add = subparsers.add_parser("add")
    p_add.add_argument("--task-id", dest="task_id", default=None)
    p_add.add_argument("--content", default=None)
    p_add.add_argument("--content-file", dest="content_file", default=None)
    p_add.add_argument("--marker", default=None)
    p_add.add_argument("--upsert", action="store_true")
    p_add.add_argument("--json", action="store_true")

    p_upd = subparsers.add_parser("update")
    p_upd.add_argument("--comment-id", dest="comment_id", default=None)
    p_upd.add_argument("--content", default=None)
    p_upd.add_argument("--content-file", dest="content_file", default=None)
    p_upd.add_argument("--json", action="store_true")

    p_del = subparsers.add_parser("delete")
    p_del.add_argument("--comment-id", dest="comment_id", default=None)
    p_del.add_argument("--yes", action="store_true")
    p_del.add_argument("--json", action="store_true")

    p_list = subparsers.add_parser("list")
    p_list.add_argument("--task-id", dest="task_id", default=None)
    p_list.add_argument("--project-id", dest="project_id", default=None)
    p_list.add_argument("--limit", type=int, default=50)
    p_list.add_argument("--cursor", default=None)
    p_list.add_argument("--all", action="store_true")
    p_list.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    def _run() -> tuple[dict[str, Any], int]:
        args = _build_parser().parse_args(argv)
        if args.subcommand == "add":
            return _handle_add(args)
        if args.subcommand == "update":
            return _handle_update(args)
        if args.subcommand == "delete":
            return _handle_delete(args)
        if args.subcommand == "list":
            return _handle_list(args)
        raise TodoistValidationError("missing_subcommand")

    return run_cli("comments", _run)


if __name__ == "__main__":
    raise SystemExit(main())
