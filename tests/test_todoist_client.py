"""Unit tests for scripts/_todoist_client.py (network-free)."""

from __future__ import annotations

import io
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock
import urllib.error

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _todoist_client as client  # noqa: E402


SAMPLE_TOKEN = "todoist-secret-token-do-not-leak"


def _make_secrets_doc(token: str = SAMPLE_TOKEN, account: str = "primary@example.com") -> dict:
    return {
        "integrations": {
            "todoist": {
                "accounts": {
                    account: {"apiToken": token}
                }
            }
        }
    }


class _FakeHttpResponse:
    def __init__(self, status: int, body: str) -> None:
        self.status = status
        self._body = body.encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_FakeHttpResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


class SecretsResolutionTests(unittest.TestCase):
    def test_prefers_dot_agents_secrets_in_workspace_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = pathlib.Path(tmp) / "ws"
            (ws / ".agents").mkdir(parents=True)
            (ws / ".agents" / "secrets.json").write_text(
                json.dumps(_make_secrets_doc("token-from-dot-agents")),
                encoding="utf-8",
            )
            (ws / "secrets.json").write_text(
                json.dumps(_make_secrets_doc("token-from-ws-root")),
                encoding="utf-8",
            )

            with mock.patch.dict(os.environ, {"WORKSPACE_ROOT": str(ws)}, clear=False):
                token = client.load_api_token()

            self.assertEqual(token, "token-from-dot-agents")

    def test_falls_back_from_empty_dot_agents_secrets_to_workspace_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = pathlib.Path(tmp) / "ws"
            (ws / ".agents").mkdir(parents=True)
            (ws / ".agents" / "secrets.json").write_text(
                json.dumps({"integrations": {}}),
                encoding="utf-8",
            )
            (ws / "secrets.json").write_text(
                json.dumps(_make_secrets_doc("token-from-fallback")),
                encoding="utf-8",
            )

            with mock.patch.dict(os.environ, {"WORKSPACE_ROOT": str(ws)}, clear=False):
                token = client.load_api_token()

            self.assertEqual(token, "token-from-fallback")

    def test_falls_back_to_home_openclaw_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            openclaw = home / ".openclaw"
            openclaw.mkdir(parents=True)
            (openclaw / "secrets.json").write_text(
                json.dumps(_make_secrets_doc("token-from-openclaw")),
                encoding="utf-8",
            )
            isolated_cwd = pathlib.Path(tmp) / "empty_cwd"
            isolated_cwd.mkdir()

            with mock.patch.dict(
                os.environ,
                {"WORKSPACE_ROOT": str(isolated_cwd), "PWD": str(isolated_cwd)},
                clear=False,
            ), mock.patch("pathlib.Path.home", return_value=home), mock.patch.object(
                client, "REPO_ROOT", isolated_cwd
            ), mock.patch.object(
                client, "SKILL_ROOT", isolated_cwd
            ):
                token = client.load_api_token()

            self.assertEqual(token, "token-from-openclaw")

    def test_token_field_variants_and_account_selection(self) -> None:
        doc = {
            "integrations": {
                "todoist": {
                    "accounts": {
                        "first": {"token": "tok-1"},
                        "second": {"accessToken": "tok-2"},
                    }
                }
            }
        }
        self.assertEqual(client.resolve_token(secrets=doc), "tok-1")
        self.assertEqual(client.resolve_token(secrets=doc, account="second"), "tok-2")

    def test_missing_secrets_file_raises_validation_or_config_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty = pathlib.Path(tmp) / "nowhere"
            empty.mkdir()
            with mock.patch.dict(
                os.environ,
                {"WORKSPACE_ROOT": str(empty), "PWD": str(empty)},
                clear=False,
            ), mock.patch("pathlib.Path.home", return_value=empty), mock.patch.object(
                client, "REPO_ROOT", empty
            ), mock.patch.object(
                client, "SKILL_ROOT", empty
            ), mock.patch("pathlib.Path.cwd", return_value=empty):
                with self.assertRaises(Exception) as ctx:
                    client.load_secrets_json()
                self.assertIn("missing_secrets_file", str(ctx.exception))


class AssertServerIdTests(unittest.TestCase):
    def test_accepts_valid_id_and_strips_whitespace(self) -> None:
        self.assertEqual(client.assert_server_id("  123456789  ", "task_id"), "123456789")

    def test_rejects_empty_id(self) -> None:
        with self.assertRaises(Exception) as ctx:
            client.assert_server_id("   ", "task_id")
        self.assertIn("missing_task_id", str(ctx.exception))

    def test_rejects_tmp_placeholder_id(self) -> None:
        with self.assertRaises(Exception) as ctx:
            client.assert_server_id("tmp-abc123", "project_id")
        self.assertIn("placeholder_id_not_allowed:project_id", str(ctx.exception))


class CanonicalEnvelopeTests(unittest.TestCase):
    def test_envelope_has_exact_canonical_keys(self) -> None:
        env = client.make_envelope(
            action="create_task",
            success=True,
            state="created",
            message="Task created.",
            data={"task": {"id": "1"}},
        )
        self.assertEqual(
            set(env.keys()),
            {"action", "success", "state", "message", "data", "error"},
        )
        self.assertEqual(env["action"], "create_task")
        self.assertTrue(env["success"])
        self.assertEqual(env["state"], "created")
        self.assertEqual(env["message"], "Task created.")
        self.assertEqual(env["data"], {"task": {"id": "1"}})
        self.assertIsNone(env["error"])

    def test_error_envelope_never_leaks_token(self) -> None:
        err = client.TodoistApiError(
            f"Bearer {SAMPLE_TOKEN} failed",
            status=401,
            body={"error": "unauthorized", "header": f"Bearer {SAMPLE_TOKEN}"},
        )
        env = client.error_envelope(action="list_tasks", error=err, token=SAMPLE_TOKEN)
        serialized = json.dumps(env)
        self.assertNotIn(SAMPLE_TOKEN, serialized)
        self.assertFalse(env["success"])
        self.assertIsNotNone(env["error"])


class RequestJsonTests(unittest.TestCase):
    def test_request_json_sends_auth_and_parses_json(self) -> None:
        captured = {}

        def fake_urlopen(req, timeout=None):
            captured["url"] = req.full_url
            captured["method"] = req.get_method()
            captured["headers"] = {k.lower(): v for k, v in req.header_items()}
            captured["body"] = req.data.decode("utf-8") if req.data else None
            return _FakeHttpResponse(200, json.dumps({"id": "T1"}))

        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = client.request_json(
                method="POST",
                path="/tasks",
                body={"content": "Buy milk", "due_string": "tomorrow"},
                secrets=_make_secrets_doc(),
            )

        self.assertEqual(res, {"id": "T1"})
        self.assertEqual(captured["method"], "POST")
        self.assertEqual(captured["url"], "https://api.todoist.com/api/v1/tasks")
        self.assertEqual(captured["headers"]["authorization"], f"Bearer {SAMPLE_TOKEN}")
        self.assertEqual(captured["headers"]["content-type"], "application/json")
        self.assertEqual(
            json.loads(captured["body"]),
            {"content": "Buy milk", "due_string": "tomorrow"},
        )

    def test_request_json_handles_empty_204_body(self) -> None:
        with mock.patch(
            "urllib.request.urlopen",
            return_value=_FakeHttpResponse(204, ""),
        ):
            res = client.request_json(
                method="POST",
                path="/tasks/123/close",
                secrets=_make_secrets_doc(),
            )
        self.assertIsNone(res)

    def test_request_json_raises_api_error_on_http_error(self) -> None:
        http_err = urllib.error.HTTPError(
            url="https://api.todoist.com/api/v1/tasks",
            code=400,
            msg="Bad Request",
            hdrs=None,
            fp=io.BytesIO(json.dumps({"error": "invalid_argument"}).encode("utf-8")),
        )
        with mock.patch("urllib.request.urlopen", side_effect=http_err):
            with self.assertRaises(client.TodoistApiError) as ctx:
                client.request_json(
                    method="POST",
                    path="/tasks",
                    body={"content": "x"},
                    secrets=_make_secrets_doc(),
                )
        self.assertEqual(ctx.exception.status, 400)
        self.assertEqual(ctx.exception.body, {"error": "invalid_argument"})


if __name__ == "__main__":
    unittest.main()
