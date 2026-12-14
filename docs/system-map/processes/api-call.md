---
type: process
universe: live
status: verified
entity: scripts/_todoist_client.py
consumes: [client.md]
produces: [cli.md]
verified_at: 2026-12-14
revision: 436eb69640d5c31c50c735fef4f534e2cb6bda10
---

# API-Call (REST)

Einzelner REST-Aufruf von Python-3-CLI-Skripten über den gemeinsamen Client.

## Why this shape
Jedes Skript validiert Argumente lokal, der Client bündelt Auth, URL-Bau, HTTP, Secret-Redaction und den kanonischen JSON-Envelope — Retries und Rate-Limits bewusst nicht im Client (CLI-Skripte bleiben dünn).

## Steps
1. CLI-Skript parst Argumente über `CliArgumentParser` und validiert Pflichtfelder (Nutzungs-/Validierungsfehler: `TodoistValidationError` → `error_envelope` + Exit 2, z. B. `scripts/list_tasks.py`).
2. Skript ruft `request_json` mit `method`, `path`, `query`/`body` (`scripts/_todoist_client.py`).
3. Client liest per `resolve_token` / `load_api_token` das Bearer-Token aus der Secrets-Kette — kein Caching.
4. `_build_url` setzt Query-Params und lässt `None`/`''` weg; Body wird als UTF-8-JSON serialisiert.
5. `urllib.request.urlopen` sendet an `https://api.todoist.com/api/v1...`; Response-Body wird als JSON, `None` (bei 204/leer) oder `{raw}` gelesen.
6. HTTP-/Transportfehler: `TodoistApiError` (`http_<status>`, `status`, redigiertes `body`); `run_cli` gibt `error_envelope` auf stderr aus und beendet mit Exit 1.
7. Erfolg: `run_cli` gibt den kanonischen Envelope `{action, success, state, message, data, error}` via `print_json` auf stdout aus (Exit 0).

## If you change this
- **Hits:** Alle CLI-Skripte (`scripts/*.py`), Error-Envelope-Verbraucher, netzfreie Test-Strategie (`tests/test_todoist_*.py`).
- **Does not hit:** Sync-Form-Encoding (`todoist_sync` hat eigenen Pfad); kuratierte Referenzen.

## Surfaces
Externer Endpoint `api.todoist.com` (Bearer); aufgerufen von CLI-Skripten dieses Repos.

## See
Client-Karte: [Client](../objects/client.md). [Änderungsrouting](../effects/CONTEXT.md).
