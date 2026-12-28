---
id: service-manual-pd90
kind: service_manual
title: Pampa Ironworks PD-90 crawler tractor service manual
revision: B
effective: 2026-01-15
access: dealer
---

## PD-90 case bolt torque

:::meta
id: service-manual-pd90#case-bolts
status: current
models: PD-90
:::

This crawler tractor section covers PD-90 case bolt torque. It applies to the PD-90, serials 1 and above. The torque is 320 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:torque-case-bolts | Torque the case bolts | tool:torque-wrench | part:PD-1001 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:torque-wrench | Torque wrench |
:::

:::parts
| id | name | superseded_by |
| part:PD-1001 | Case bolt | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:pd90-case-bolts | PD-90 case bolt torque | torque | 320 | N·m | [1,) | procedure:torque-case-bolts |
:::

## PD-90 track tension before serial 8000

:::meta
id: service-manual-pd90#track-tension
status: current
models: PD-90
:::

This crawler tractor section covers PD-90 track tension before serial 8000. It applies to the PD-90, serials 1 up to but not including 8000. The pressure is 2800 kPa. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::fault
| id | name | indicates |
| fault:E42 | E42 | cause:track-tension-loss |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:track-tension-loss | Low track tension | component:track-frame | procedure:adjust-track-tension |
| cause:stretched-track-chain | Stretched track chain | component:track-frame | procedure:adjust-track-tension |
:::

:::component
| id | name |
| component:track-frame | Track frame |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:adjust-track-tension | Adjust the track tension | tool:track-pump | part:PD-1507 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:track-pump | Track pump |
:::

:::parts
| id | name | superseded_by |
| part:PD-1507 | Track adjuster seal current | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::pressure
| id | name | quantity | value | unit | serials | procedure |
| spec:pd90-track-low | PD-90 track tension before serial 8000 | pressure | 2800 | kPa | [1,8000) | procedure:adjust-track-tension |
:::

## PD-90 cutting edge bolt in the service manual

:::meta
id: service-manual-pd90#edge-bolt
status: current
models: PD-90
:::

If the cutting edge is bent, this service manual lists the cutting edge bolt torque as 410 N·m for the PD-90, serials 1 up to but not including 8000. Another current source states a different torque for the same serials. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::symptom
| id | name | indicates |
| symptom:bent-cutting-edge | Cutting edge is bent | cause:bent-cutting-edge |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:bent-cutting-edge | Bent cutting edge | component:blade | procedure:replace-cutting-edge |
:::

:::component
| id | name |
| component:blade | Blade |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-cutting-edge | Replace the cutting edge | tool:edge-wrench | part:PD-2702 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:edge-wrench | Edge wrench |
:::

:::parts
| id | name | superseded_by |
| part:PD-2702 | Cutting edge bolt current | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:pd90-edge-bolt-b | PD-90 cutting edge bolt in the service manual | torque | 410 | N·m | [1,8000) | procedure:replace-cutting-edge |
:::

## Jacking points

:::meta
id: service-manual-pd90#jacking
status: current
models: PD-90
:::

This check is current. The crawler tractor jacking points is for the PD-90. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Fluid level check

:::meta
id: service-manual-pd90#fluid-level
status: current
models: PD-90
:::

This check is current. The crawler tractor fluid level check is for the PD-90. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Engine belt inspection

:::meta
id: service-manual-pd90#belt
status: current
models: PD-90
:::

This check is current. The crawler tractor engine belt inspection is for the PD-90. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Lamp check

:::meta
id: service-manual-pd90#lamps
status: current
models: PD-90
:::

This check is current. The crawler tractor lamp check is for the PD-90. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::
