"""A tiny corpus for the parser tests. It is not the shipped data set."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

_PX = """---
id: service-manual-px210
kind: service_manual
title: Pampa Ironworks PX-210 excavator service manual
revision: B
effective: 2026-01-15
access: dealer
---

## Swing motor seal

:::meta
id: service-manual-px210#swing-motor-seal
status: current
models: PX-210
:::

Synthetic Pampa Ironworks text for the PX-210 swing seal. Before serial 5000 the torque is 210 N·m.

:::applies
PX-210 [1,)
:::

:::fault
| id | name | indicates |
| fault:E42 | E42 | cause:worn-swing-seal |
:::

:::symptom
| id | name | indicates |
| symptom:slow-swing | Slow swing | cause:worn-swing-seal |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:worn-swing-seal | Worn swing seal | component:swing-motor | procedure:replace-swing-seal |
:::

:::component
| id | name |
| component:swing-motor | Swing motor |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-swing-seal | Replace the swing seal | tool:seal-driver | part:PX-7731-C | safety:hydraulic-lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:swing-torque-before-5000 | Swing seal torque before serial 5000 | torque | 210 | N·m | [1,5000) | procedure:replace-swing-seal |
:::

:::tools
| id | name |
| tool:seal-driver | Seal driver |
:::

:::parts
| id | name | superseded_by |
| part:PX-7731-C | Swing seal kit C | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Walk around

:::meta
id: service-manual-px210#walk-around
status: current
models: PX-210
:::

Walk around the PX-210 before a repair. This check does not set a torque. Lock out the hydraulics.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::
"""

_PL = """---
id: service-manual-pl150
kind: service_manual
title: Pampa Ironworks PL-150 wheel loader service manual
revision: B
effective: 2026-01-15
access: dealer
---

## Return filter

:::meta
id: service-manual-pl150#return-filter
status: current
models: PL-150
:::

Synthetic Pampa Ironworks text for the PL-150 return filter. The pressure is 850 kPa on every serial.

:::applies
PL-150 [1,)
:::

:::fault
| id | name | indicates |
| fault:E17 | E17 | cause:clogged-return-filter |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:clogged-return-filter | Clogged return filter | component:hydraulic-filter | procedure:replace-return-filter |
:::

:::component
| id | name |
| component:hydraulic-filter | Hydraulic filter |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-return-filter | Replace the return filter | tool:filter-wrench | part:PL-1001 | safety:hydraulic-lockout |
:::

:::pressure
| id | name | quantity | value | unit | serials | procedure |
| spec:pl150-filter-pressure | PL-150 return filter pressure | pressure | 850 | kPa | [1,) | procedure:replace-return-filter |
:::

:::tools
| id | name |
| tool:filter-wrench | Filter wrench |
:::

:::parts
| id | name | superseded_by |
| part:PL-1001 | Case bolt | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::
"""

_CATALOG = """part_id,name,superseded_by,model
part:PX-7731-A,Swing seal kit A,part:PX-7731-B,PX-210
part:PX-7731-B,Swing seal kit B,part:PX-7731-C,PX-210
part:PX-7731-C,Swing seal kit C,-,PX-210
part:PL-1001,Case bolt,-,PL-150
"""

_REPORT = {
    "id": "00000000-0000-4000-8000-000000000001",
    "model": "PX-210",
    "serial": 4200,
    "symptom_id": "symptom:slow-swing",
    "cause_id": "cause:worn-swing-seal",
    "procedure_id": "procedure:replace-swing-seal",
    "fixed": True,
    "note": "The swing seal was replaced and the lockout stayed in place.",
    "status": "verified",
    "reviewed_by": "shop-reviewer",
    "reviewed_at": "2026-10-15T11:00:00-03:00",
}


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "postgres: needs DATABASE_URL and PostgreSQL with pgvector")


@pytest.fixture
def tiny_data(tmp_path: Path) -> Path:
    return write_tiny(tmp_path)


def write_tiny(root: Path) -> Path:
    data = root / "data"
    (data / "manuals" / "px210").mkdir(parents=True)
    (data / "manuals" / "pl150").mkdir(parents=True)
    (data / "parts").mkdir()
    (data / "field").mkdir()
    (data / "manuals" / "px210" / "service-b.md").write_text(_PX, encoding="utf-8")
    (data / "manuals" / "pl150" / "service-b.md").write_text(_PL, encoding="utf-8")
    (data / "parts" / "catalog.csv").write_text(_CATALOG, encoding="utf-8")
    (data / "field" / "reports.jsonl").write_text(
        json.dumps(_REPORT, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    planned = {"sections": ["service-manual-px210#swing-motor-seal", "service-manual-px210#walk-around"]}
    (data / "planned_conflict.json").write_text(json.dumps(planned), encoding="utf-8")
    return data
