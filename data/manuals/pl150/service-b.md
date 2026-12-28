---
id: service-manual-pl150
kind: service_manual
title: Pampa Ironworks PL-150 wheel loader service manual
revision: B
effective: 2026-01-15
access: dealer
---

## PL-150 case bolt torque

:::meta
id: service-manual-pl150#case-bolts
status: current
models: PL-150
:::

This wheel loader section covers PL-150 case bolt torque. It applies to the PL-150, serials 1 and above. The torque is 180 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PL-150 [1,)
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:torque-case-bolts | Torque the case bolts | tool:torque-wrench | part:PL-1001 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:torque-wrench | Torque wrench |
:::

:::parts
| id | name | superseded_by |
| part:PL-1001 | Case bolt | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:pl150-case-bolts | PL-150 case bolt torque | torque | 180 | N·m | [1,) | procedure:torque-case-bolts |
:::

## PL-150 arm pin torque before serial 3000

:::meta
id: service-manual-pl150#arm-pin
status: current
models: PL-150
:::

This wheel loader section covers PL-150 arm pin torque before serial 3000. It applies to the PL-150, serials 1 up to but not including 3000. Arm pin play points to the pin bushing. The torque is 150 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PL-150 [1,)
:::

:::symptom
| id | name | indicates |
| symptom:arm-pin-play | Arm pin play | cause:loose-pin-bushing |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:loose-pin-bushing | Loose pin bushing | component:linkage | procedure:replace-pin-bushing |
| cause:worn-bucket-pins | Worn bucket pins | component:bucket | procedure:replace-pin-bushing |
:::

:::component
| id | name |
| component:linkage | Linkage |
| component:bucket | Bucket |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-pin-bushing | Replace the pin bushing | tool:pin-press | part:PL-1103 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:pin-press | Pin press |
:::

:::parts
| id | name | superseded_by |
| part:PL-1103 | Arm pin current | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:pl150-pin-low | PL-150 arm pin torque before serial 3000 | torque | 150 | N·m | [1,3000) | procedure:replace-pin-bushing |
:::

## PL-150 return filter pressure

:::meta
id: service-manual-pl150#return-filter
status: current
models: PL-150
:::

This wheel loader section covers PL-150 return filter pressure. It applies to the PL-150, serials 1 and above. The pressure is 850 kPa. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PL-150 [1,)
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
| spec:pl150-filter-pressure | PL-150 return filter pressure | pressure | 850 | kPa | [1,) | procedure:replace-return-filter |
:::

## PL-150 relief pressure

:::meta
id: service-manual-pl150#relief-valve
status: current
models: PL-150
:::

This wheel loader section covers PL-150 relief pressure. It applies to the PL-150, serials 1 and above. The pressure is 18000 kPa. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PL-150 [1,)
:::

:::fault
| id | name | indicates |
| fault:E42 | E42 | cause:loader-pump-wear |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:loader-pump-wear | Worn loader pump | component:main-pump | procedure:replace-relief-valve |
:::

:::component
| id | name |
| component:main-pump | Main pump |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-relief-valve | Replace the relief valve | tool:pressure-gauge | part:PL-1004 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:pressure-gauge | Pressure gauge |
:::

:::parts
| id | name | superseded_by |
| part:PL-1004 | Relief valve | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::pressure
| id | name | quantity | value | unit | serials | procedure |
| spec:pl150-relief | PL-150 relief pressure | pressure | 18000 | kPa | [1,) | procedure:replace-relief-valve |
:::

## Jacking points

:::meta
id: service-manual-pl150#jacking
status: current
models: PL-150
:::

This check is current. The wheel loader jacking points is for the PL-150. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PL-150 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Fluid level check

:::meta
id: service-manual-pl150#fluid-level
status: current
models: PL-150
:::

This check is current. The wheel loader fluid level check is for the PL-150. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PL-150 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Engine belt inspection

:::meta
id: service-manual-pl150#belt
status: current
models: PL-150
:::

This check is current. The wheel loader engine belt inspection is for the PL-150. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PL-150 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Lamp check

:::meta
id: service-manual-pl150#lamps
status: current
models: PL-150
:::

This check is current. The wheel loader lamp check is for the PL-150. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PL-150 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::
