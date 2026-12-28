# Corpus format

Pampa Ironworks is a fictional manufacturer. The PX-210 is an excavator, the PL-150 is a wheel loader, and the PD-90 is a crawler tractor. Every torque and pressure is synthetic. Do not use these values on a real machine.

The manuals are the source. The graph is read from the blocks below, not from the prose. A line inside a block that does not match stops the build and names the file and the line.

## Manual

A file under `manuals/` starts with this front matter, keys in this order:

```
---
id: service-manual-px210
kind: service_manual
title: Pampa Ironworks PX-210 excavator service manual
revision: B
effective: 2026-01-15
access: dealer
---
```

`kind` is `service_manual` or `service_bulletin`. `access` is `public`, `dealer`, or `internal`.

Each section starts with `## `, then `:::meta`, then prose, then the other blocks. `:::applies` is required. Prose is at least 40 characters and is not turned into edges.

```
:::meta
id: service-manual-px210#swing-motor-seal
status: current
models: PX-210
:::

:::applies
PX-210 [1,)
:::
```

`status` is `current` or `superseded`. The id starts with the document id. A serial range is `[start,end)` or `[start,)`, the same spelling as a Postgres `int4range`.

Tables use the header exactly. `torque` and `pressure` rows carry their own serial range. Other edges use the `:::applies` range.

```
:::fault
| id | name | indicates |
:::

:::symptom
| id | name | indicates |
:::

:::cause
| id | name | located_in | fixed_by |
:::

:::component
| id | name |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
:::

:::pressure
| id | name | quantity | value | unit | serials | procedure |
:::

:::tools
| id | name |
:::

:::parts
| id | name | superseded_by |
:::

:::safety
| id | name |
:::
```

`superseded_by` is `-` when the part is current. A part row must match `parts/catalog.csv`. The legal units are `N·m` (middle dot) for torque and `kPa` for pressure. `scripts/check_data.py` rejects any other unit.

## Catalog, notes, and the one allowed conflict

`parts/catalog.csv` header: `part_id,name,superseded_by,model`.

`field/reports.jsonl` is one JSON object per line. Keys, in order: `id`, `model`, `serial`, `symptom_id`, `cause_id`, `procedure_id`, `fixed`, `note`, `status`, `reviewed_by`, `reviewed_at`. `pending` keeps the review fields null. A note is stored as text and does not change the graph.

`planned_conflict.json` names the one pair of current sections that are allowed to disagree. Any other overlapping serial range with two values fails the check.

## Load into PostgreSQL

Run `uv run python scripts/check_data.py` to check the files locally. To load them into
a dedicated corpus database, apply `migrations/001_init.sql` and set `DATABASE_URL`
for that database. Then run `uv run python -m equip.ingest --write-postgres`.

A load synchronizes service manuals, bulletins, and catalogs in one transaction.
Removed files lose their sections and graph edges. Unchanged edges retain their
IDs. The loader leaves existing field reports intact, including application reviews,
and seeds reports whose IDs are missing. Changed section text clears that section's
embedding so retrieval can regenerate it. A repeated load keeps unchanged text and
embeddings in place.
