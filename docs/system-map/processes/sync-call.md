---
type: process
universe: live
status: verified
entity: scripts/sync_resources.py
consumes: [client.md, sync.md]
produces: [cli.md]
verified_at: 2026-12-14
revision: 436eb69640d5c31c50c735fef4f534e2cb6bda10
---

# Sync-Call

Zustandsabruf (Voll- oder Delta) über `POST /sync`.

## Why this shape
Ein Request für mehrere Ressourcentypen mit `sync_token`-Fortsetzung; Schreib-Commands sind dokumentiert aber im Skill noch nicht ausgeführt.

## Steps
1. CLI parst `--sync-token` (Default `*`) und `--resources` (Default `projects,items,sections,labels`; Kommaliste oder JSON-Array) in `scripts/sync_resources.py` (`_parse_resources`, `main`).
2. `todoist_sync` liest das Bearer-Token frisch über `resolve_token` (`scripts/_todoist_client.py`).
3. Client sendet Form-encoded `sync_token` und `resource_types`-JSON per `urllib.request.urlopen` an `POST /sync`.
4. Nicht-ok: `TodoistApiError` → kanonischer `error_envelope` auf stderr mit Exit 1; ok: kanonischer Envelope `{action, success, state, message, data, error}` mit `data: {requested, sync_token, full_sync, resource_keys, sync_data}` auf stdout (Exit 0).
5. Aufrufer persistiert den neuen `sync_token` für Delta-Folgeabrufe (Regel: `references/sync.md`), `full_sync` gibt an, ob der Abruf vollständig war.

## If you change this
- **Hits:** `todoist_sync`-Export, `sync_resources.py`, Rate-Limit-Beachtung (100 full/1000 partial per 15 min), Resource-Typ-Katalog.
- **Does not hit:** REST-Lesepfade; Secret-Resolvierung selbst.

## Surfaces
Externer Endpoint `api.todoist.com/api/v1/sync` (Bearer); aufgerufen aus Agent-Workspaces. Kein Sync-Token-Speicher im Repository.

## See
Sync-Karte: [Sync](../objects/sync.md). Limits/Idempotenz: [references/limits-and-errors.md](../../../references/limits-and-errors.md). [Änderungsrouting](../effects/CONTEXT.md).
