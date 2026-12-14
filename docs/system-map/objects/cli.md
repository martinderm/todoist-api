---
type: object
cluster: adapter
universe: live
status: verified
entity: scripts/create_tasks.py
verified_at: 2026-12-14
revision: 436eb69640d5c31c50c735fef4f534e2cb6bda10
---

# CLI

Dünne Python-3-CLI-Skripte (Stdlib-only) über dem gemeinsamen Client; jeder Aufruf liefert den kanonischen JSON-Envelope `{action, success, state, message, data, error}` auf stdout bzw. stderr.

## Why this shape
Skripte bleiben austauschbare Adapter; Argument-Parsing (`CliArgumentParser`) und Fehler-Semantik (Exit `0` Erfolg, `1` API/Transport/Total-Batch-Failure, `2` Usage/Validierung/Config) folgen einem gemeinsamen Muster. Exportierbare reine Funktionen und `if __name__ == "__main__":` (Windows-sicher, `#4`) machen alle CLIs netzfrei testbar.

## Shape
Lesen: `list_tasks.py` listet Tasks (`--limit` 1–200, `--cursor`, `--project-id`, `--section-id`, `--label`, `--filter`, `--ids`, `--all` Cursor-Pagination bis `next_cursor` null, `--compact` Projektion auf `id, content, project_id, section_id, parent_id, due, deadline, priority, labels`); `list_projects.py` analog über `GET /projects`; `get_task.py` lädt einen Task (`/tasks/<id>` mit `tmp-`-Guard). Schreiben & Lifecycle (`#9`): `create_task.py` und `create_tasks.py` senden `due_string`, `due_date`, `due_lang`, `deadline_date`, `labels`, `parent_id` als **Top-Level-Felder** an `POST /tasks` (nie verschachtelte `due`/`deadline`-Objekte); `create_tasks.py` validiert Batch-Payloads fail-loud (`batch_payload_must_be_array`, `batch_empty`, `batch_entry_invalid:<i>:missing_content`, `batch_source_conflict`, `missing_batch_source`, `batch_file_not_found`, `batch_file_unreadable`) und liefert Exit 0 bei Teilerfolg, Exit 1 bei Totalversagen. `update_task.py` nutzt `POST /tasks/{id}` und/oder `POST /tasks/{id}/move` (`--project-id`, `--section-id`, `--parent-id`); `close_task.py` (`POST /tasks/{id}/close`); `reopen_task.py` (`POST /tasks/{id}/reopen`); `delete_task.py` (`DELETE /tasks/{id}`, ohne `--yes` Dry-Run). Comments (`#7`): `comments.py` (`add`, `update`, `delete --yes`, `list`) mit `--marker`, `--upsert` (Exit 2 `marker_ambiguous` bei >1 Treffer), `--content-file <path|->` (UTF-8 mehrzeilig, max. 1 trailing Newline entfernt, Exit 2 `missing_content` wenn leer). Sections & Sync: `create_section.py` (`--find-or-create` mit 20-Seiten-Guard `section_pagination_limit_exceeded`), `quick_add_task.py`, `sync_resources.py`.

- [scripts/list_tasks.py](../../../scripts/list_tasks.py) — `main`, `_compact_task`
- [scripts/list_projects.py](../../../scripts/list_projects.py) — `main`
- [scripts/get_task.py](../../../scripts/get_task.py) — `main`
- [scripts/create_task.py](../../../scripts/create_task.py) — `main`
- [scripts/create_tasks.py](../../../scripts/create_tasks.py) — `parse_tasks_payload`, `build_task_body`, `create_tasks`, `main`
- [scripts/update_task.py](../../../scripts/update_task.py) — `main`
- [scripts/close_task.py](../../../scripts/close_task.py) — `main`
- [scripts/reopen_task.py](../../../scripts/reopen_task.py) — `main`
- [scripts/delete_task.py](../../../scripts/delete_task.py) — `main`
- [scripts/comments.py](../../../scripts/comments.py) — `_handle_add`, `_handle_update`, `_handle_delete`, `_handle_list`, `main`
- [scripts/quick_add_task.py](../../../scripts/quick_add_task.py) — `main`
- [scripts/create_section.py](../../../scripts/create_section.py) — `find_section_by_name`, `find_or_create_section`, `create_section`, `main`
- [scripts/sync_resources.py](../../../scripts/sync_resources.py) — `main`

## Connected to
[Client](client.md), [Todoist-Schema](todoist-schema.md), [Sync](sync.md), [Qualität](quality.md). Prozesse: [api-call](../processes/api-call.md), [sync-call](../processes/sync-call.md).

## If you change this
- **Hits:** CLI-Regressionen in `tests/test_todoist_cli.py`, README-Schnellstart, SKILL.md-Skriptverzeichnis, System-Map-Karten [CLI](cli.md) und [Qualität](quality.md).
- **Does not hit:** Secret-Resolvierung solange nur konsumiert; kuratierte Referenzen.

## Surfaces
CLI-Aufrufe aus dem Skill-Root (`python -B scripts/<name>.py`); stdout ist maschinenlesbarer JSON-Envelope, stderr trägt Fehler-Envelopes.

## See
Skriptverzeichnis und Einsatzregeln: [SKILL.md](../../../SKILL.md). Comments-Referenz: [references/comments.md](../../../references/comments.md). [Änderungsrouting](../effects/CONTEXT.md).
