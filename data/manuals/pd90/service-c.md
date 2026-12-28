---
id: service-manual-pd90-systems
kind: service_manual
title: Pampa Ironworks PD-90 crawler tractor systems manual
revision: C
effective: 2025-11-01
access: dealer
---

## PD-90 cutting edge bolt in the systems manual

:::meta
id: service-manual-pd90-systems#edge-bolt
status: current
models: PD-90
:::

This current crawler tractor manual states the cutting edge bolt torque as 455 N·m for the PD-90, serials 1 up to but not including 8000. Another current source states a different torque for the same serials. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:pd90-edge-bolt-c | PD-90 cutting edge bolt in the systems manual | torque | 455 | N·m | [1,8000) | procedure:replace-cutting-edge |
:::

## PD-90 return filter pressure

:::meta
id: service-manual-pd90-systems#return-filter
status: current
models: PD-90
:::

This crawler tractor section covers PD-90 return filter pressure. It applies to the PD-90, serials 1 and above. The pressure is 950 kPa. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::fault
| id | name | indicates |
| fault:E17 | E17 | cause:clogged-return-filter |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-return-filter | Replace the return filter | tool:filter-wrench | part:PX-2205 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:filter-wrench | Filter wrench |
:::

:::parts
| id | name | superseded_by |
| part:PX-2205 | Return filter element current | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::pressure
| id | name | quantity | value | unit | serials | procedure |
| spec:pd90-filter-pressure | PD-90 return filter pressure | pressure | 950 | kPa | [1,) | procedure:replace-return-filter |
:::

## PD-90 relief pressure

:::meta
id: service-manual-pd90-systems#relief-valve
status: current
models: PD-90
:::

This crawler tractor section covers PD-90 relief pressure. It applies to the PD-90, serials 1 and above. The pressure is 22000 kPa. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-relief-valve | Replace the relief valve | tool:pressure-gauge | part:PD-1005 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:pressure-gauge | Pressure gauge |
:::

:::parts
| id | name | superseded_by |
| part:PD-1005 | Relief valve | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::pressure
| id | name | quantity | value | unit | serials | procedure |
| spec:pd90-relief | PD-90 relief pressure | pressure | 22000 | kPa | [1,) | procedure:replace-relief-valve |
:::

## PD-90 cylinder gland torque

:::meta
id: service-manual-pd90-systems#cylinder
status: current
models: PD-90
:::

This crawler tractor section covers PD-90 cylinder gland torque. It applies to the PD-90, serials 1 and above. The torque is 300 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:reseal-cylinder | Reseal the cylinder | tool:seal-kit | part:PD-1009 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:seal-kit | Seal kit |
:::

:::parts
| id | name | superseded_by |
| part:PD-1009 | Cylinder seal | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:pd90-cylinder | PD-90 cylinder gland torque | torque | 300 | N·m | [1,) | procedure:reseal-cylinder |
:::

## PD-90 sprocket nut torque

:::meta
id: service-manual-pd90-systems#sprocket
status: current
models: PD-90
:::

Unusual noise at the PD-90 final drive may point to a worn sprocket. Before serial 8000, the sprocket nut torque is 560 N·m. From serial 8000, see the separate late-series section. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::symptom
| id | name | indicates |
| symptom:unusual-noise | Unusual noise | cause:worn-sprocket |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:worn-sprocket | Worn sprocket | component:final-drive | procedure:replace-sprocket |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-sprocket | Replace the sprocket | tool:sprocket-puller | part:PD-1015 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:sprocket-puller | Sprocket puller |
:::

:::parts
| id | name | superseded_by |
| part:PD-1015 | Sprocket | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:pd90-sprocket | PD-90 sprocket nut torque | torque | 560 | N·m | [1,8000) | procedure:replace-sprocket |
:::

## PD-90 sprocket nut torque from serial 8000

:::meta
id: service-manual-pd90-systems#sprocket-late
status: current
models: PD-90
:::

The PD-90 late-series sprocket uses a revised retaining nut. For serial 8000 and later the sprocket nut torque is 585 N·m.

:::applies
PD-90 [8000,)
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:pd90-sprocket-late | PD-90 late-series sprocket nut torque | torque | 585 | N·m | [8000,) | procedure:replace-sprocket |
:::

## Cab air filter

:::meta
id: service-manual-pd90-systems#cab-filter
status: current
models: PD-90
:::

This check is current. The crawler tractor cab air filter is for the PD-90. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Transport tie-down

:::meta
id: service-manual-pd90-systems#transport
status: current
models: PD-90
:::

This check is current. The crawler tractor transport tie-down is for the PD-90. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Safety decal check

:::meta
id: service-manual-pd90-systems#decals
status: current
models: PD-90
:::

This check is current. The crawler tractor safety decal check is for the PD-90. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Park and shutdown

:::meta
id: service-manual-pd90-systems#park
status: current
models: PD-90
:::

This check is current. The crawler tractor park and shutdown is for the PD-90. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PD-90 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::
