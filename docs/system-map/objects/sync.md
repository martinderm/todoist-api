---
type: object
cluster: domain
universe: live
status: verified
entity: scripts/sync_resources.py
verified_at: 2026-12-14
revision: 436eb69640d5c31c50c735fef4f534e2cb6bda10
---

# Sync

Inkrementeller Zustandsabruf über den Sync-Endpunkt; der Skill liest, schreibt aber keine Sync-Commands.

## Why this shape
Effizienter Mehrressourcen-Abruf in einem Request statt vieler REST-Calls; Schreib-Batching (Command-UUIDs, `temp_id`) ist dokumentiert aber im Skill noch nicht verdrahtet.

## Shape
`sync_resources.py` parst `--sync-token` (Default `*`) und `--resources` (Kommaliste oder JSON-Array; Default `["projects","items","sections","labels"]`) und ruft `todoist_sync` auf, das `sync_token` und `resource_types` als urlencoded Form an `POST /sync` sendet. Ausgabe im kanonischen JSON-Envelope `{action, success, state, message, data, error}` mit `data: {requested, sync_token, full_sync, resource_keys, sync_data}`. Für Folgeabrufe ist der zurückgegebene `sync_token` zu persistieren; `full_sync` unterscheidet Erst- von Delta-Abruf. Verwendete Resource-Typen umfassen u. a. `projects`, `items`, `sections`, `labels`; `items` sind Tasks in Sync-Sprech. Sync-Command-Batching (max. 100 Commands/Request, UUID-Idempotenz, `temp_id_mapping`) ist als Referenzwissen in `references/limits-and-errors.md` kuratiert, aber kein Skript führt Commands aus.

- [scripts/sync_resources.py](../../../scripts/sync_resources.py) — `_parse_resources`, `main`
- [scripts/_todoist_client.py](../../../scripts/_todoist_client.py) — `todoist_sync`
- [references/sync.md](../../../references/sync.md) — `references/sync.md:5`
- [references/limits-and-errors.md](../../../references/limits-and-errors.md) — `references/limits-and-errors.md:14`

## Connected to
[Client](client.md), [Todoist-Schema](todoist-schema.md), [CLI](cli.md), [Qualität](quality.md). Prozesse: [sync-call](../processes/sync-call.md).

## If you change this
- **Hits:** `todoist_sync`-Export und dessen Aufrufer, Sync-Referenzen, Resource-Typ-Katalog.
- **Does not hit:** REST-Lesepfade (`list_tasks.py`, `get_task.py`); Secret-Konvention.

## Surfaces
Aufgerufen als CLI (`python -B scripts/sync_resources.py`) aus Agent-Workspaces; gelesen wird die externe Todoist-Sync-API. Kein lokaler Sync-Status im Repository (kein `sync_token`-Speicher).

## See
Kuratierte Sync-Regeln: [references/sync.md](../../../references/sync.md). [Änderungsrouting](../effects/CONTEXT.md).
