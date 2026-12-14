"""Unit and CLI subprocess tests for Todoist Python 3 scripts (network-free)."""

from __future__ import annotations

import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _todoist_client as client  # noqa: E402
import close_task  # noqa: E402
import comments  # noqa: E402
import create_section  # noqa: E402
import create_task  # noqa: E402
import create_tasks  # noqa: E402
import delete_task  # noqa: E402
import get_task  # noqa: E402
import list_projects  # noqa: E402
import list_tasks  # noqa: E402
import quick_add_task  # noqa: E402
import reopen_task  # noqa: E402
import sync_resources  # noqa: E402
import update_task  # noqa: E402


SECRETS_DOC = {
    "integrations": {
        "todoist": {
            "accounts": {
                "primary@example.com": {"apiToken": "todoist-test-token"}
            }
        }
    }
}


def _assert_canonical_envelope(testcase: unittest.TestCase, env: dict, *, success: bool) -> None:
    testcase.assertEqual(
        set(env.keys()),
        {"action", "success", "state", "message", "data", "error"},
    )
    testcase.assertIsInstance(env["action"], str)
    testcase.assertEqual(env["success"], success)
    testcase.assertIsInstance(env["state"], str)
    testcase.assertIsInstance(env["message"], str)


class CreateTaskPayloadTests(unittest.TestCase):
    def test_create_task_sends_top_level_v1_fields_never_nested(self) -> None:
        calls = []

        def fake_request(**kwargs):
            calls.append(kwargs)
            return {"id": "T100", "content": "Review PR"}

        stdout = io.StringIO()
        with mock.patch.object(create_task, "request_json", side_effect=fake_request), mock.patch(
            "sys.stdout", stdout
        ):
            code = create_task.main(
                [
                    "--content",
                    "Review PR",
                    "--project-id",
                    "P1",
                    "--section-id",
                    "S1",
                    "--parent-id",
                    "P0",
                    "--priority",
                    "3",
                    "--due-string",
                    "tomorrow at 9am",
                    "--due-date",
                    "2026-12-15",
                    "--due-lang",
                    "en",
                    "--deadline-date",
                    "2026-12-20",
                    "--labels",
                    "work,urgent",
                ]
            )

        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)
        body = calls[0]["body"]
        self.assertEqual(body["content"], "Review PR")
        self.assertEqual(body["project_id"], "P1")
        self.assertEqual(body["section_id"], "S1")
        self.assertEqual(body["parent_id"], "P0")
        self.assertEqual(body["priority"], 3)
        self.assertEqual(body["due_string"], "tomorrow at 9am")
        self.assertEqual(body["due_date"], "2026-12-15")
        self.assertEqual(body["due_lang"], "en")
        self.assertEqual(body["deadline_date"], "2026-12-20")
        self.assertEqual(body["labels"], ["work", "urgent"])
        self.assertNotIn("due", body)
        self.assertNotIn("deadline", body)

        env = json.loads(stdout.getvalue())
        _assert_canonical_envelope(self, env, success=True)
        self.assertEqual(env["data"]["task"]["id"], "T100")


class BatchCreateTasksTests(unittest.TestCase):
    def test_batch_validation_errors(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            create_tasks.parse_tasks_payload('{"content": "x"}')
        self.assertIn("batch_payload_must_be_array", str(ctx.exception))

        with self.assertRaises(ValueError) as ctx:
            create_tasks.parse_tasks_payload("[]")
        self.assertIn("batch_empty", str(ctx.exception))

        with self.assertRaises(ValueError) as ctx:
            create_tasks.parse_tasks_payload(json.dumps([{"description": "missing"}]))
        self.assertIn("batch_entry_invalid:0:missing_content", str(ctx.exception))

    def test_batch_source_conflict_and_missing_source_exit_2(self) -> None:
        stderr = io.StringIO()
        with mock.patch("sys.stderr", stderr):
            code_missing = create_tasks.main([])
        self.assertEqual(code_missing, 2)
        self.assertIn("missing_batch_source", stderr.getvalue())

        stderr = io.StringIO()
        with mock.patch("sys.stderr", stderr):
            code_conflict = create_tasks.main(["--file", "a.json", "--stdin"])
        self.assertEqual(code_conflict, 2)
        self.assertIn("batch_source_conflict", stderr.getvalue())

    def test_batch_sends_top_level_v1_fields_and_partial_success_exits_0(self) -> None:
        entries = [
            {
                "content": "First",
                "due_string": "today",
                "deadline_date": "2026-12-20",
                "labels": ["ops"],
                "parent_id": "PAR1",
            },
            {"content": "Second"},
        ]
        calls = []

        def fake_request(**kwargs):
            calls.append(kwargs)
            if len(calls) == 2:
                raise client.TodoistApiError("http_400", status=400, body={"error": "bad"})
            return {"id": "T1"}

        with tempfile.TemporaryDirectory() as tmp:
            batch_file = pathlib.Path(tmp) / "tasks.json"
            batch_file.write_text(json.dumps(entries), encoding="utf-8")
            stdout = io.StringIO()
            with mock.patch.object(create_tasks, "request_json", side_effect=fake_request), mock.patch(
                "sys.stdout", stdout
            ):
                code = create_tasks.main(["--file", str(batch_file)])

        self.assertEqual(code, 0)
        body0 = calls[0]["body"]
        self.assertEqual(body0["due_string"], "today")
        self.assertEqual(body0["deadline_date"], "2026-12-20")
        self.assertEqual(body0["labels"], ["ops"])
        self.assertEqual(body0["parent_id"], "PAR1")
        self.assertNotIn("due", body0)
        self.assertNotIn("deadline", body0)

        env = json.loads(stdout.getvalue())
        _assert_canonical_envelope(self, env, success=True)
        self.assertEqual(env["data"]["created"], 1)
        self.assertEqual(env["data"]["failed_count"], 1)

    def test_batch_total_failure_exits_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            batch_file = pathlib.Path(tmp) / "tasks.json"
            batch_file.write_text(json.dumps([{"content": "Only"}]), encoding="utf-8")
            stdout = io.StringIO()
            with mock.patch.object(
                create_tasks,
                "request_json",
                side_effect=client.TodoistApiError("http_500", status=500, body={"error": "boom"}),
            ), mock.patch("sys.stdout", stdout):
                code = create_tasks.main(["--file", str(batch_file)])

        self.assertEqual(code, 1)
        env = json.loads(stdout.getvalue())
        _assert_canonical_envelope(self, env, success=False)
        self.assertEqual(env["data"]["created"], 0)
        self.assertEqual(env["data"]["failed_count"], 1)

    def test_batch_failure_redacts_bearer_token(self) -> None:
        secret = "secret-batch-token-xyz"
        err = client.TodoistApiError(
            f"Bearer {secret} rejected",
            status=401,
            body={"auth": f"Bearer {secret}"},
        )
        with tempfile.TemporaryDirectory() as tmp:
            batch_file = pathlib.Path(tmp) / "tasks.json"
            batch_file.write_text(json.dumps([{"content": "Only"}]), encoding="utf-8")
            stdout = io.StringIO()
            with mock.patch.object(create_tasks, "request_json", side_effect=err), mock.patch(
                "sys.stdout", stdout
            ):
                code = create_tasks.main(["--file", str(batch_file)])

        self.assertEqual(code, 1)
        raw_out = stdout.getvalue()
        self.assertNotIn(secret, raw_out)
        self.assertIn("[REDACTED]", raw_out)


class TaskLifecycleTests(unittest.TestCase):
    def test_update_task_sends_top_level_fields_and_move(self) -> None:
        calls = []

        def fake_request(**kwargs):
            calls.append(kwargs)
            return {"id": "T1", "content": "Updated"}

        stdout = io.StringIO()
        with mock.patch.object(update_task, "request_json", side_effect=fake_request), mock.patch(
            "sys.stdout", stdout
        ):
            code = update_task.main(
                [
                    "--task-id",
                    "T1",
                    "--content",
                    "Updated",
                    "--due-date",
                    "2026-12-31",
                    "--deadline-date",
                    "2027-01-05",
                    "--labels",
                    "a,b",
                    "--project-id",
                    "P2",
                ]
            )

        self.assertEqual(code, 0)
        paths = [c["path"] for c in calls]
        self.assertIn("/tasks/T1", paths)
        self.assertIn("/tasks/T1/move", paths)
        update_call = next(c for c in calls if c["path"] == "/tasks/T1")
        self.assertEqual(update_call["body"]["due_date"], "2026-12-31")
        self.assertEqual(update_call["body"]["deadline_date"], "2027-01-05")
        self.assertEqual(update_call["body"]["labels"], ["a", "b"])
        self.assertNotIn("due", update_call["body"])
        self.assertNotIn("deadline", update_call["body"])
        move_call = next(c for c in calls if c["path"] == "/tasks/T1/move")
        self.assertEqual(move_call["body"], {"project_id": "P2"})

        env = json.loads(stdout.getvalue())
        _assert_canonical_envelope(self, env, success=True)

    def test_close_and_reopen_task(self) -> None:
        calls = []

        def fake_request(**kwargs):
            calls.append(kwargs)
            return None

        stdout = io.StringIO()
        with mock.patch.object(close_task, "request_json", side_effect=fake_request), mock.patch(
            "sys.stdout", stdout
        ):
            self.assertEqual(close_task.main(["--task-id", "T9"]), 0)
        self.assertEqual(calls[-1]["path"], "/tasks/T9/close")
        self.assertEqual(calls[-1]["method"], "POST")
        _assert_canonical_envelope(self, json.loads(stdout.getvalue()), success=True)

        stdout = io.StringIO()
        with mock.patch.object(reopen_task, "request_json", side_effect=fake_request), mock.patch(
            "sys.stdout", stdout
        ):
            self.assertEqual(reopen_task.main(["--task-id", "T9"]), 0)
        self.assertEqual(calls[-1]["path"], "/tasks/T9/reopen")
        self.assertEqual(calls[-1]["method"], "POST")
        _assert_canonical_envelope(self, json.loads(stdout.getvalue()), success=True)

    def test_delete_task_requires_yes_for_mutation(self) -> None:
        calls = []

        def fake_request(**kwargs):
            calls.append(kwargs)
            return None

        stdout = io.StringIO()
        with mock.patch.object(delete_task, "request_json", side_effect=fake_request), mock.patch(
            "sys.stdout", stdout
        ):
            code = delete_task.main(["--task-id", "T9"])
        self.assertEqual(code, 0)
        self.assertEqual(calls, [])
        env = json.loads(stdout.getvalue())
        _assert_canonical_envelope(self, env, success=True)
        self.assertEqual(env["state"], "dry_run")

        stdout = io.StringIO()
        with mock.patch.object(delete_task, "request_json", side_effect=fake_request), mock.patch(
            "sys.stdout", stdout
        ):
            code = delete_task.main(["--task-id", "T9", "--yes"])
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["method"], "DELETE")
        self.assertEqual(calls[0]["path"], "/tasks/T9")


class ListTasksAndSectionsTests(unittest.TestCase):
    def test_list_tasks_all_paginates_and_compact_projects_fields(self) -> None:
        pages = [
            {
                "results": [
                    {
                        "id": "1",
                        "content": "A",
                        "project_id": "P1",
                        "section_id": None,
                        "parent_id": None,
                        "due": {"string": "today"},
                        "deadline": None,
                        "priority": 4,
                        "labels": ["x"],
                        "extra_noise": "ignore_me",
                    }
                ],
                "next_cursor": "cur-2",
            },
            {
                "results": [
                    {
                        "id": "2",
                        "content": "B",
                        "project_id": "P1",
                        "section_id": "S1",
                        "parent_id": "1",
                        "due": None,
                        "deadline": {"date": "2026-12-30"},
                        "priority": 1,
                        "labels": [],
                        "extra_noise": "ignore_me_too",
                    }
                ],
                "next_cursor": None,
            },
        ]

        stdout = io.StringIO()
        with mock.patch.object(list_tasks, "request_json", side_effect=pages), mock.patch(
            "sys.stdout", stdout
        ):
            code = list_tasks.main(["--all", "--compact"])

        self.assertEqual(code, 0)
        env = json.loads(stdout.getvalue())
        _assert_canonical_envelope(self, env, success=True)
        tasks = env["data"]["tasks"]
        self.assertEqual(len(tasks), 2)
        self.assertEqual(
            set(tasks[0].keys()),
            {
                "id",
                "content",
                "project_id",
                "section_id",
                "parent_id",
                "due",
                "deadline",
                "priority",
                "labels",
            },
        )
        self.assertNotIn("extra_noise", tasks[0])

    def test_create_section_find_or_create_enforces_20_page_guard(self) -> None:
        infinite_pages = [
            {"results": [{"id": f"S{i}", "name": "Other"}], "next_cursor": f"c{i+1}"}
            for i in range(25)
        ]
        stderr = io.StringIO()
        with mock.patch.object(create_section, "request_json", side_effect=infinite_pages), mock.patch(
            "sys.stderr", stderr
        ):
            code = create_section.main(
                ["--name", "Target", "--project-id", "P1", "--find-or-create"]
            )
        self.assertEqual(code, 1)
        self.assertIn("section_pagination_limit_exceeded", stderr.getvalue())


class CommentsCliTests(unittest.TestCase):
    def test_comments_add_multiline_content_file_and_stdin(self) -> None:
        calls = []

        def fake_request(**kwargs):
            calls.append(kwargs)
            return {"id": "C1", "content": kwargs["body"]["content"]}

        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "note.md"
            p.write_text("Line 1\nLine 2 — UTF-8 ✓\n", encoding="utf-8")
            stdout = io.StringIO()
            with mock.patch.object(comments, "request_json", side_effect=fake_request), mock.patch(
                "sys.stdout", stdout
            ):
                code = comments.main(["add", "--task-id", "T1", "--content-file", str(p)])

        self.assertEqual(code, 0)
        self.assertEqual(calls[0]["body"]["content"], "Line 1\nLine 2 — UTF-8 ✓")

        stdin = io.StringIO("From stdin\n")
        stdout = io.StringIO()
        with mock.patch.object(comments, "request_json", side_effect=fake_request), mock.patch(
            "sys.stdin", stdin
        ), mock.patch("sys.stdout", stdout):
            code = comments.main(["add", "--task-id", "T1", "--content-file", "-"])
        self.assertEqual(code, 0)
        self.assertEqual(calls[1]["body"]["content"], "From stdin")

    def test_comments_empty_content_fails_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp) / "empty.md"
            p.write_text("\n", encoding="utf-8")
            stderr = io.StringIO()
            with mock.patch("sys.stderr", stderr):
                code = comments.main(["add", "--task-id", "T1", "--content-file", str(p)])
        self.assertEqual(code, 2)
        self.assertIn("missing_content", stderr.getvalue())

    def test_comments_upsert_creates_updates_or_fails_ambiguous(self) -> None:
        # 0 matches -> POST /comments
        calls = []

        def fake_create(**kwargs):
            calls.append(kwargs)
            if kwargs.get("method", "GET") == "GET":
                return {"results": [{"id": "C0", "content": "Unrelated"}], "next_cursor": None}
            return {"id": "C_NEW", "content": kwargs["body"]["content"]}

        stdout = io.StringIO()
        with mock.patch.object(comments, "request_json", side_effect=fake_create), mock.patch(
            "sys.stdout", stdout
        ):
            code = comments.main(
                ["add", "--task-id", "T1", "--content", "[sync:1] Hello", "--marker", "[sync:1]", "--upsert"]
            )
        self.assertEqual(code, 0)
        self.assertEqual(calls[-1]["path"], "/comments")
        self.assertEqual(calls[-1]["method"], "POST")

        # 1 match -> POST /comments/{id}
        calls.clear()

        def fake_update(**kwargs):
            calls.append(kwargs)
            if kwargs.get("method", "GET") == "GET":
                return {
                    "results": [{"id": "C42", "content": "[sync:1] Old"}],
                    "next_cursor": None,
                }
            return {"id": "C42", "content": kwargs["body"]["content"]}

        stdout = io.StringIO()
        with mock.patch.object(comments, "request_json", side_effect=fake_update), mock.patch(
            "sys.stdout", stdout
        ):
            code = comments.main(
                ["add", "--task-id", "T1", "--content", "[sync:1] New", "--marker", "[sync:1]", "--upsert"]
            )
        self.assertEqual(code, 0)
        self.assertEqual(calls[-1]["path"], "/comments/C42")
        self.assertEqual(calls[-1]["method"], "POST")

        # >1 matches -> exit 2 marker_ambiguous
        def fake_ambiguous(**kwargs):
            return {
                "results": [
                    {"id": "C1", "content": "[sync:1] A"},
                    {"id": "C2", "content": "[sync:1] B"},
                ],
                "next_cursor": None,
            }

        stderr = io.StringIO()
        with mock.patch.object(comments, "request_json", side_effect=fake_ambiguous), mock.patch(
            "sys.stderr", stderr
        ):
            code = comments.main(
                ["add", "--task-id", "T1", "--content", "[sync:1] New", "--marker", "[sync:1]", "--upsert"]
            )
        self.assertEqual(code, 2)
        self.assertIn("marker_ambiguous", stderr.getvalue())
        self.assertIn("C1", stderr.getvalue())
        self.assertIn("C2", stderr.getvalue())

    def test_comments_delete_requires_yes_and_list_paginates(self) -> None:
        calls = []

        def fake_req(**kwargs):
            calls.append(kwargs)
            return None

        stdout = io.StringIO()
        with mock.patch.object(comments, "request_json", side_effect=fake_req), mock.patch(
            "sys.stdout", stdout
        ):
            self.assertEqual(comments.main(["delete", "--comment-id", "C7"]), 0)
        self.assertEqual(calls, [])
        self.assertEqual(json.loads(stdout.getvalue())["state"], "dry_run")

        stdout = io.StringIO()
        with mock.patch.object(comments, "request_json", side_effect=fake_req), mock.patch(
            "sys.stdout", stdout
        ):
            self.assertEqual(comments.main(["delete", "--comment-id", "C7", "--yes"]), 0)
        self.assertEqual(calls[0]["method"], "DELETE")
        self.assertEqual(calls[0]["path"], "/comments/C7")

        pages = [
            {"results": [{"id": "C1"}], "next_cursor": "n1"},
            {"results": [{"id": "C2"}], "next_cursor": None},
        ]
        stdout = io.StringIO()
        with mock.patch.object(comments, "request_json", side_effect=pages), mock.patch(
            "sys.stdout", stdout
        ):
            self.assertEqual(comments.main(["list", "--task-id", "T1", "--all"]), 0)
        env = json.loads(stdout.getvalue())
        self.assertEqual([c["id"] for c in env["data"]["comments"]], ["C1", "C2"])


class SubprocessMainGuardTests(unittest.TestCase):
    def test_windows_main_guard_exit_2_and_canonical_envelope_across_scripts(self) -> None:
        cases = [
            ("create_task.py", []),
            ("create_tasks.py", []),
            ("update_task.py", []),
            ("close_task.py", []),
            ("reopen_task.py", []),
            ("delete_task.py", []),
            ("get_task.py", []),
            ("create_section.py", []),
            ("quick_add_task.py", []),
            ("list_tasks.py", ["--limit", "999"]),
            ("comments.py", ["delete"]),
        ]
        for script_name, args in cases:
            with self.subTest(script=script_name):
                proc = subprocess.run(
                    [sys.executable, "-B", str(SCRIPTS_DIR / script_name), *args],
                    capture_output=True,
                    text=True,
                    cwd=str(REPO_ROOT),
                    check=False,
                )
                self.assertEqual(proc.returncode, 2, f"{script_name} stderr={proc.stderr}")
                env = json.loads(proc.stderr)
                _assert_canonical_envelope(self, env, success=False)

    def test_delete_task_dry_run_via_subprocess(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS_DIR / "delete_task.py"), "--task-id", "12345"],
            capture_output=True,
            text=True,
            cwd=str(REPO_ROOT),
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        env = json.loads(proc.stdout)
        _assert_canonical_envelope(self, env, success=True)
        self.assertEqual(env["state"], "dry_run")


if __name__ == "__main__":
    unittest.main()
