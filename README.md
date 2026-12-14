# todoist-api skill

Kompakter Skill für Todoist-Workflows rund um Tasks, Projects, Quick Add, Sync und Webhooks.

## Inhalt

- [SKILL.md](SKILL.md): Arbeitsregeln und Einsatzbereich des Skills
- [scripts/](scripts/): wiederverwendbare Python-3-Skripte (Stdlib-only) für die Todoist API v1
- [references/](references/): kuratierte Fachreferenzen zur Todoist-Doku
- [docs/system-map/README.md](docs/system-map/README.md): ICM System-Map (Repository-Katalog für Änderungen)

## Lokale Todo-Wissensschicht (Dual-Evidence-Standard)

Für diesen Skill ist Todoist das operative System of Record. Die lokale Wissensschicht trennt normatives Routing-Wissen (Säule 1) von flüchtigen Dedupe-/Review-States (Säule 2):

### Säule 1 (Normativ — `memory/references/todos/`):
- `README.md` — Zweck & Struktur der Todo-Konfiguration
- `todoist-usage.md` — Leitlinien für Prioritäten, Sections & Fälligkeiten
- `routing-rules.md` — Semantische Zuordnungsregeln zu Projekten
- `projects.json` — Lokaler Cache bekannter Projekt- und Section-IDs

### Säule 2 (Empirisch — `memory/evidence/todos/` oder `data/todos/`):
- `created-tasks.json` — Minimaler Trace- und Dedupe-Index bereits angelegter Tasks
- `review-queue.json` — Vorgemerkte unklare Triage-Fälle zur menschlichen Prüfung

Empfohlenes Betriebsmodell:

1. Ein Agent erkennt aus Mail (`mail-desk`), Meeting (`fireflies-api`/`zoom-api`) oder Event (`event-documentation`) ein mögliches Todo.
2. Der Skill nutzt die Regeln aus `memory/references/todos/`, um zu entscheiden, ob überhaupt ein echter Task angelegt werden soll.
3. Wenn Zielprojekt, Formulierung und Dringlichkeit klar sind, wird der Task in Todoist mit **Factored Attribution** angelegt (Herkunftsnachweis im Feld `description`).
4. Lokal wird nur minimale Trace-Information für Dedupe oder spätere Nachvollziehbarkeit gespeichert.
5. Unklare Fälle werden lokal als Review-Fälle vorgemerkt statt blind angelegt.

Wichtig:

- Keine Vollspiegelung aller Todoist-Tasks lokal.
- Kein konkurrierendes lokales Task-System aufbauen.
- Bei allen abgeleiteten Todoist-Tasks Beschreibungen standardmäßig minimieren:
  - kurze operative Handlungsanweisung in eigenen Worten
  - Herkunftsnachweis (`message_id`, `meeting_id`, `event_slug` oder Beleganker `[EVID-...]`)

## Voraussetzungen

- Python 3.10+ (Stdlib-only, keine pip-Abhängigkeiten)
- Secrets in einer der folgenden Dateien (in dieser Reihenfolge geprüft, pro erkanntem Workspace-Root zuerst):
  - `<workspace>/.agents/secrets.json`
  - `<workspace>/secrets.json`
  - `secrets.json` im Skill-Root (Fallback)
  - `~/.openclaw/secrets.json`
- Die Kandidatenkette liest Dateien so lange, bis eine Todoist-Credentials (`integrations.todoist.accounts`) enthält; eine lokale `secrets.json` anderer Tools blockiert den Fallback nicht.
- Sicherheitsregel: `secrets.json` niemals committen oder in Pull Requests aufnehmen.

Erwartete Struktur:

```json
{
  "integrations": {
    "todoist": {
      "accounts": {
        "<email>": {
          "apiToken": "YOUR_TODOIST_TOKEN"
        }
      }
    }
  }
}
```

Akzeptierte Fallback-Felder für bestehende Setups: `token`, `accessToken`.

## Schnellstart

Vom Repo-Root:

```bash
python -B scripts/list_projects.py --limit 10
python -B scripts/list_tasks.py --limit 10 --all --compact
python -B scripts/quick_add_task.py --text "Review project plan tomorrow 10am #Inbox"
python -B scripts/sync_resources.py --resources projects,items,sections,labels
python -B scripts/create_tasks.py --file tasks.json
python -B scripts/create_section.py --name "MM Support" --project-id <project-id> --find-or-create
python -B scripts/update_task.py --task-id <task-id> --due-string "tomorrow"
python -B scripts/close_task.py --task-id <task-id>
python -B scripts/comments.py list --task-id <task-id> --all
```

Tests (netzfrei, ohne API-Token):

```bash
python -B -m unittest discover -s tests -p "test_todoist_*.py" -v
```

## Mistral Cloud (Connector)

Für Mistral Work (Web-Chats) und `office-intelligence/task-desk` läuft der Todoist-Zugriff primär über einen **custom HTTP-Connector** (Web-Chats haben keinen Code-Interpreter-Netzwerkzugriff).

Connector anlegen (Studio → Connectors → + Add connector → Custom connector → HTTP; Ablauf siehe [docs.mistral.ai/studio/connectors/http-connectors](https://docs.mistral.ai/studio/connectors/http-connectors)):

- **Server URL (Base-URL):** `https://api.todoist.com/api/v1`
- **Auth:** API key — Key-Name `Authorization`, Wert `Bearer <token>` (im Connectors Gateway als Credential `todoist-api-token` hinterlegt; Referenz für Agents/Sandboxes: `secret:workspace:todoist-api-token`). Der Token-Wert verlässt das Gateway nie und gehört nicht in dieses Repo, in PRs oder Doku.
- **OpenAPI-Spec:** Datei oder öffentliche URL (OpenAPI 3.0/3.1/3.2, JSON/YAML) importieren — Studio legt daraus pro Operation ein Tool an. Import-Datei im Repo: [`references/openapi/todoist-api-v1.openapi.json`](references/openapi/todoist-api-v1.openapi.json) (kuratierte Spec für den täglichen Bedarf — Tasks/Projects/Sections/Labels/Comments/Reminders/User/Activity/Sync — abgeleitet aus der Live-Doku https://developer.todoist.com/api/v1/ und dem offiziellen Doist-SDK, Stand 2026-11-23; Todoist veröffentlicht keine stabile öffentliche Spec-URL — bei Drift gegen die Live-Doku prüfen). Alternative ohne Spec-Import: offizieller MCP-Server `https://ai.todoist.net/mcp`.
- **Sync-Endpoint** (falls separat angebunden): `POST https://api.todoist.com/api/v1/sync`

Regel: API-Details (Endpoints, Pagination, Rate Limits, Fehler) immer live von https://developer.todoist.com holen und in `references/sources.md` protokollieren. Lokal in Vibe/Cloud-Sandboxes weiterhin mit `scripts/` und Secrets aus `secrets.json` arbeiten (siehe Voraussetzungen).

## Lizenz

MIT, siehe [LICENSE](LICENSE).
