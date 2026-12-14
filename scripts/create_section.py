#!/usr/bin/env python3
"""Create or find-or-create a Todoist section."""

from __future__ import annotations

import pathlib
import sys
from typing import Any

_SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from _todoist_client import (  # noqa: E402
    CliArgumentParser,
    TodoistApiError,
    TodoistValidationError,
    assert_server_id,
    make_envelope,
    request_json,
    run_cli,
)

SECTION_PAGINATION_PAGE_LIMIT = 20


def find_section_by_name(
    *,
    name: str,
    project_id: str,
    secrets: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Paginate GET /sections for project_id and return matching section or None."""
    cursor: str | None = None
    pages = 0

    while True:
        pages += 1
        if pages > SECTION_PAGINATION_PAGE_LIMIT:
            raise TodoistApiError("section_pagination_limit_exceeded")

        query: dict[str, Any] = {"project_id": project_id, "limit": 200}
        if cursor:
            query["cursor"] = cursor

        data = request_json(method="GET", path="/sections", query=query, secrets=secrets)
        results = data.get("results", []) if isinstance(data, dict) else []
        for section in results:
            if isinstance(section, dict) and section.get("name") == name:
                return section

        next_cursor = data.get("next_cursor") if isinstance(data, dict) else None
        if not next_cursor:
            return None
        cursor = next_cursor


def find_or_create_section(
    *,
    name: str,
    project_id: str,
    order: int | None = None,
    secrets: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return existing section by name or create a new one."""
    resolved_project_id = assert_server_id(project_id, "project_id")
    existing = find_section_by_name(
        name=name,
        project_id=resolved_project_id,
        secrets=secrets,
    )
    if existing is not None:
        return {"section": existing, "created": False, "existing": True}

    body: dict[str, Any] = {"name": name, "project_id": resolved_project_id}
    if order is not None:
        body["order"] = order
    created = request_json(method="POST", path="/sections", body=body, secrets=secrets)
    return {"section": created, "created": True, "existing": False}


def create_section(
    *,
    name: str,
    project_id: str,
    order: int | None = None,
    secrets: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create a new section in Todoist."""
    resolved_project_id = assert_server_id(project_id, "project_id")
    body: dict[str, Any] = {"name": name, "project_id": resolved_project_id}
    if order is not None:
        body["order"] = order
    created = request_json(method="POST", path="/sections", body=body, secrets=secrets)
    return {"section": created, "created": True, "existing": False}


def _build_parser() -> CliArgumentParser:
    parser = CliArgumentParser(description="Create or find-or-create a Todoist section.")
    parser.add_argument("--name", default=None)
    parser.add_argument("--project-id", dest="project_id", default=None)
    parser.add_argument("--order", type=int, default=None)
    parser.add_argument("--find-or-create", dest="find_or_create", action="store_true")
    parser.add_argument("--json", action="store_true", help="Output canonical JSON (default).")
    return parser


def main(argv: list[str] | None = None) -> int:
    def _run() -> tuple[dict[str, Any], int]:
        args = _build_parser().parse_args(argv)
        if not args.name or not str(args.name).strip():
            raise TodoistValidationError("missing_name")
        if not args.project_id:
            raise TodoistValidationError("missing_project_id")

        if args.find_or_create:
            result = find_or_create_section(
                name=args.name,
                project_id=args.project_id,
                order=args.order,
            )
        else:
            result = create_section(
                name=args.name,
                project_id=args.project_id,
                order=args.order,
            )

        state = "existing" if result.get("existing") else "created"
        env = make_envelope(
            action="create_section",
            success=True,
            state=state,
            message=f"Section {state}.",
            data=result,
        )
        return env, 0

    return run_cli("create_section", _run)


if __name__ == "__main__":
    raise SystemExit(main())
