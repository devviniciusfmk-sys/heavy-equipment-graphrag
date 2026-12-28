---
id: service-manual-px210-systems
kind: service_manual
title: Pampa Ironworks PX-210 excavator systems manual
revision: C
effective: 2025-11-01
access: dealer
---

## PX-210 slew bearing torque

:::meta
id: service-manual-px210-systems#slew-bearing
status: current
models: PX-210
:::

This excavator section covers PX-210 slew bearing torque. It applies to the PX-210, serials 1 and above. The torque is 380 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::fault
| id | name | indicates |
| fault:E31 | E31 | cause:worn-slew-bearing |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:worn-slew-bearing | Worn slew bearing | component:swing-motor | procedure:shim-slew-bearing |
:::

:::component
| id | name |
| component:swing-motor | Swing motor |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:shim-slew-bearing | Shim the slew bearing | tool:feeler-gauge | part:PX-1010 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:feeler-gauge | Feeler gauge |
:::

:::parts
| id | name | superseded_by |
| part:PX-1010 | Slew shim | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-slew | PX-210 slew bearing torque | torque | 380 | N·m | [1,) | procedure:shim-slew-bearing |
:::

## PX-210 sprocket nut torque

:::meta
id: service-manual-px210-systems#sprocket
status: current
models: PX-210
:::

This excavator section covers PX-210 sprocket nut torque. It applies to the PX-210, serials 1 and above. The torque is 520 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::symptom
| id | name | indicates |
| symptom:unusual-noise | Unusual noise | cause:worn-sprocket |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:worn-sprocket | Worn sprocket | component:final-drive | procedure:replace-sprocket |
:::

:::component
| id | name |
| component:final-drive | Final drive |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-sprocket | Replace the sprocket | tool:sprocket-puller | part:PX-1014 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:sprocket-puller | Sprocket puller |
:::

:::parts
| id | name | superseded_by |
| part:PX-1014 | Sprocket | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-sprocket | PX-210 sprocket nut torque | torque | 520 | N·m | [1,) | procedure:replace-sprocket |
:::

## PX-210 brake disc torque

:::meta
id: service-manual-px210-systems#brake
status: current
models: PX-210
:::

This excavator section covers PX-210 brake disc torque. It applies to the PX-210, serials 1 and above. The torque is 120 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::cause
| id | name | located_in | fixed_by |
| cause:glazed-brake-disc | Glazed brake disc | component:brake | procedure:replace-brake-disc |
:::

:::component
| id | name |
| component:brake | Brake |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-brake-disc | Replace the brake disc | tool:brake-tool | part:PX-1016 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:brake-tool | Brake tool |
:::

:::parts
| id | name | superseded_by |
| part:PX-1016 | Brake disc | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-brake | PX-210 brake disc torque | torque | 120 | N·m | [1,) | procedure:replace-brake-disc |
:::

## PX-210 accumulator pressure

:::meta
id: service-manual-px210-systems#accumulator
status: current
models: PX-210
:::

This excavator section covers PX-210 accumulator pressure. It applies to the PX-210, serials 1 and above. The pressure is 4000 kPa. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::cause
| id | name | located_in | fixed_by |
| cause:failed-accumulator | Failed accumulator | component:main-pump | procedure:recharge-accumulator |
:::

:::component
| id | name |
| component:main-pump | Main pump |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:recharge-accumulator | Recharge the accumulator | tool:charge-kit | part:PX-8801 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:charge-kit | Charge kit |
:::

:::parts
| id | name | superseded_by |
| part:PX-8801 | Accumulator bladder current | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::pressure
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-accumulator | PX-210 accumulator pressure | pressure | 4000 | kPa | [1,) | procedure:recharge-accumulator |
:::

## PX-210 linkage lock torque

:::meta
id: service-manual-px210-systems#linkage
status: current
models: PX-210
:::

This excavator section covers PX-210 linkage lock torque. It applies to the PX-210, serials 1 and above. The torque is 55 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::cause
| id | name | located_in | fixed_by |
| cause:misadjusted-linkage | Misadjusted linkage | component:linkage | procedure:adjust-linkage |
:::

:::component
| id | name |
| component:linkage | Linkage |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:adjust-linkage | Adjust the linkage | tool:linkage-gauge | part:PX-1001 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:linkage-gauge | Linkage gauge |
:::

:::parts
| id | name | superseded_by |
| part:PX-1001 | Case bolt | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-linkage | PX-210 linkage lock torque | torque | 55 | N·m | [1,) | procedure:adjust-linkage |
:::

## Cab air filter

:::meta
id: service-manual-px210-systems#cab-filter
status: current
models: PX-210
:::

This check is current. The excavator cab air filter is for the PX-210. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Transport tie-down

:::meta
id: service-manual-px210-systems#transport
status: current
models: PX-210
:::

This check is current. The excavator transport tie-down is for the PX-210. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Safety decal check

:::meta
id: service-manual-px210-systems#decals
status: current
models: PX-210
:::

This check is current. The excavator safety decal check is for the PX-210. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Park and shutdown

:::meta
id: service-manual-px210-systems#park
status: current
models: PX-210
:::

This check is current. The excavator park and shutdown is for the PX-210. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::
