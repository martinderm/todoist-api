---
type: object
cluster: quality
universe: live
status: verified
entity: tests/
verified_at: 2026-12-14
revision: 436eb69640d5c31c50c735fef4f534e2cb6bda10
---

# Qualität

Regressionen laufen netzfrei über Python `unittest` (`python -B -m unittest discover -s tests -p "test_todoist_*.py" -v`); kein Build-Schritt, keine externen Test-Dependencies.

## Why this shape
Der Skill ist reines Python 3 (Stdlib-only); `unittest` + `unittest.mock` + `tempfile` halten die Toolchain bei null Dependencies.

## Shape
`tests/test_todoist_client.py` prüft Secrets-Kandidatenkette, `assert_server_id`, kanonischen JSON-Envelope, Token-Redaction und `request_json` (inkl. 204-Handling und `TodoistApiError`). `tests/test_todoist_cli.py` prüft Top-Level-v1-Payloads (`#9`), Batch-Validierung & Partial-/Total-Failure-Exit-Codes, Task-Lifecycle (`update_task`, `close_task`, `reopen_task`, `delete_task --yes`), `list_tasks --all --compact`, `create_section --find-or-create` (20-Seiten-Guard), `comments.py` (`add`, `update`, `delete --yes`, `list`, `--marker`, `--upsert`, `--content-file`/`-`) sowie Windows-Subprozess-Ausführung (`if __name__ == "__main__":`, `#4`).

- [tests/test_todoist_client.py](../../../tests/test_todoist_client.py)
- [tests/test_todoist_cli.py](../../../tests/test_todoist_cli.py)

## Connected to
[Client](client.md), [CLI](cli.md), [Todoist-Schema](todoist-schema.md), [Sync](sync.md).

## If you change this
- **Hits:** Verifikationskommandos in Runs, README-Test-Hinweise.
- **Does not hit:** Kuratierte Referenzen; Todoist-Endpunkte selbst.

## Surfaces
`python -B -m unittest discover -s tests -p "test_todoist_*.py" -v` ist der lokale Verifikationsbefehl ohne API-Token.

## See
Verifikationsreihenfolge im Run: [Änderungsrouting](../effects/CONTEXT.md).
