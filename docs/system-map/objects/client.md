---
type: object
cluster: adapter
universe: live
status: verified
entity: scripts/_todoist_client.py
verified_at: 2026-12-14
revision: 436eb69640d5c31c50c735fef4f534e2cb6bda10
---

# Client

Gemeinsamer Python-3-REST-/Sync-Client (Stdlib-only), Secrets-Resolvierung, Token-Redaction und kanonischer JSON-Envelope für alle Skripte.

## Why this shape
Auth, Endpoint, HTTP-Fehlerbehandlung, Secret-Redaction und Envelope-Format an einer Stelle; CLI-Skripte bleiben dünne Adapter ohne externe Dependencies.

## Shape
REST-Requests laufen über `request_json` (Base `https://api.todoist.com/api/v1`, `urllib.request`, Bearer-API-Token, 204/empty-body-Handling) und Sync-Abrufe über `todoist_sync` (`POST /sync` als `application/x-www-form-urlencoded`). `resolve_token` / `load_api_token` nutzen `load_secrets_json` mit der Kandidatenkette `.agents/secrets.json` → `secrets.json` (pro erkanntem Workspace-Root via `WORKSPACE_ROOT`, `PWD`, CWD-Ancestors, `SKILL_ROOT`) → `REPO_ROOT/secrets.json` → `~/.openclaw/secrets.json` (erstes Dokument mit `integrations.todoist.accounts` gewinnt; Token-Feldfolge `apiToken` → `token` → `accessToken`). `assert_server_id` weist leere IDs und `tmp-`-Platzhalter fail-loud mit `TodoistValidationError` (Exit 2) ab. `make_envelope` und `error_envelope` erzeugen den kanonischen Envelope `{action, success, state, message, data, error}` (`#3`) mit rekursiver Token-Redaction (`sanitize_text` / `sanitize_value`). `run_cli` mappt `TodoistValidationError` auf Exit 2, `TodoistApiError` / `TodoistError` auf Exit 1.

- [scripts/_todoist_client.py](../../../scripts/_todoist_client.py) — `resolve_workspace_root`, `candidate_secrets_paths`, `load_secrets_json`, `load_api_token`, `resolve_token`, `assert_server_id`, `make_envelope`, `error_envelope`, `request_json`, `todoist_sync`, `run_cli`

## Connected to
[CLI](cli.md), [Todoist-Schema](todoist-schema.md), [Sync](sync.md), [Qualität](quality.md). Prozesse: [api-call](../processes/api-call.md), [sync-call](../processes/sync-call.md).

## If you change this
- **Hits:** Alle Python-Skripte unter `scripts/`, Client-/CLI-Regressionen in `tests/test_todoist_client.py` und `tests/test_todoist_cli.py`, Dokumentation der Secret-Konvention in README/SKILL.md.
- **Does not hit:** Kuratierte `references/`-Inhalte; Todoist-API-Verhalten selbst.

## Surfaces
Die Endpunkte sind extern (Todoist); alle Skripte importieren `scripts/_todoist_client.py`. Secrets liegen ausschließlich in Konfigurationsdateien außerhalb des Repos.

## See
Secret-Konvention: [references/auth.md](../../../references/auth.md). Client-Tests: [tests/test_todoist_client.py](../../../tests/test_todoist_client.py). [Änderungsrouting](../effects/CONTEXT.md).
