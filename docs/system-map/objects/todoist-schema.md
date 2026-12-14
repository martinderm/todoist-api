---
type: object
cluster: domain
universe: live
status: verified
entity: references/tasks.md
verified_at: 2026-12-14
revision: 436eb69640d5c31c50c735fef4f534e2cb6bda10
---

# Todoist-Schema

Kuratierte Feldkataloge für Tasks, Comments, Projects und Sections; Quellbelege liegen in den Referenzdateien, nicht in Code-Schemata.

## Why this shape
Der Skill hält API-Wissen als kuratierte Markdown-Referenzen (kein Code-Generated-Client); jeder Eintrag trägt URL und Lesedatum. Code-Seams (CLI-Bodies) referenzieren die relevanten Felder direkt.

## Shape
Tasks: `GET /tasks` unterstützt `project_id`, `section_id`, `label`, `filter`, `ids`, `cursor`, `limit` (Default 50, max 200); `POST /tasks` und `POST /tasks/{id}` nehmen u. a. `content`, `description`, `project_id`, `section_id`, `parent_id`, `priority` (1–4), `labels` sowie Top-Level `due_string`, `due_date`, `due_lang`, `deadline_date` (nie verschachtelte `due`/`deadline`-Objekte); `POST /tasks/{id}/move` nimmt `project_id`, `section_id`, `parent_id`; `POST /tasks/{id}/close`, `POST /tasks/{id}/reopen`, `DELETE /tasks/{id}`; `POST /tasks/quick` nimmt `text`, `note`, `auto_reminder`, `parse_labels`. Comments (`references/comments.md`): `GET /comments` (`task_id` oder `project_id`, `limit`, `cursor`), `POST /comments` (`content`, `task_id`/`project_id`, optional `file_attachment`), `POST /comments/{id}` (`content`; Live-v1 akzeptiert es, auch wenn die kuratierte OpenAPI-Spec den Pfad aktuell auslässt), `DELETE /comments/{id}`. Projects: `GET /projects` mit `folder_id`/`workspace_id`. Sections: `GET /sections?project_id=` (paginiert), `POST /sections` mit `name`, `project_id`, optional `order`. OpenAPI-Minimal-Spec für den Mistral-HTTP-Connector: `references/openapi/todoist-api-v1.openapi.json`.

- [references/tasks.md](../../../references/tasks.md)
- [references/comments.md](../../../references/comments.md)
- [references/openapi/todoist-api-v1.openapi.json](../../../references/openapi/todoist-api-v1.openapi.json)
- [references/projects.md](../../../references/projects.md)
- [references/sections.md](../../../references/sections.md)
- [references/limits-and-errors.md](../../../references/limits-and-errors.md)

## Connected to
[CLI](cli.md), [Client](client.md), [Sync](sync.md), [Skill-Verhalten](skill-behavior.md).

## If you change this
- **Hits:** CLI-Body-Bau in `create_task.py`/`create_tasks.py`/`update_task.py`/`comments.py`/`create_section.py`, Query-Bau in `list_*.py`, Referenz-Kurating in `references/`.
- **Does not hit:** Secret-Resolvierung; Sync-Token-Handling.

## Surfaces
Gelesen von Agenten bei API-Operation-Planung; geschrieben von Doku-Kurating.

## See
Docs-Navigator: [references/todoist-docs.md](../../../references/todoist-docs.md). Capability-Matrix: [references/capability-matrix.md](../../../references/capability-matrix.md). [Änderungsrouting](../effects/CONTEXT.md).
