# Todoist API v1 — Comments (`#7`)

Stand: 2026-12-14  
Primärquelle: https://developer.todoist.com/api/v1/

## REST-Endpunkte

- **Kommentare auflisten:** `GET /comments`
  - Query-Parameter: `task_id` oder `project_id` (genau einer erforderlich), `limit` (1..200, Default 50), `cursor` (Cursor-Pagination via `next_cursor`).
- **Kommentar anlegen:** `POST /comments`
  - JSON-Body: `content` (Pflicht), `task_id` oder `project_id`, optional `file_attachment` (gemäß OpenAPI-Spec `todoist-api-v1.openapi.json` unterstützt `POST /comments` REST-Comment-Attachments über `file_attachment`).
- **Kommentar aktualisieren:** `POST /comments/{id}`
  - JSON-Body: `content` (Pflicht).
  - **Hinweis zur OpenAPI-Spec:** Die kuratierte `references/openapi/todoist-api-v1.openapi.json` führt `POST /comments/{id}` aktuell nicht auf, der Live-v1-Endpunkt akzeptiert `POST /comments/{id}` jedoch regulär für Updates.
- **Kommentar löschen:** `DELETE /comments/{id}`
  - Antwort: `204 No Content`. Im CLI (`scripts/comments.py delete`) standardmäßig Dry-Run, destruktive Ausführung erst mit `--yes`.

## CLI (`scripts/comments.py`)

- `add --task-id <id> (--content <text> | --content-file <path|->) [--marker <token>] [--upsert]`
  - `--content-file`: UTF-8 mehrzeilig, entfernt maximal ein abschließendes Newline (`\r\n` / `\n`); leerer Inhalt nach Trim führt zu Exit 2 (`missing_content`). `--content-file -` liest von `stdin`.
  - `--upsert`: Paginiert `GET /comments` vollständig; genau 1 Treffer, dessen `content` mit `--marker` beginnt, aktualisiert per `POST /comments/{id}`; >1 Treffer bricht mit Exit 2 (`marker_ambiguous`) und den passenden IDs ab; 0 Treffer legt per `POST /comments` neu an.
- `update --comment-id <id> (--content <text> | --content-file <path|->)`
- `delete --comment-id <id> [--yes]`
- `list (--task-id <id> | --project-id <id>) [--limit 1..200] [--cursor <c>] [--all]`
