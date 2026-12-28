---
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

This excavator section covers the swing motor seal on the PX-210. Before serial 5000 the seal torque is 210 N·m. From serial 5000, use the current bulletin. Fit part PX-7731-C. Lock out the hydraulic circuit first. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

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

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:swing-torque-before-5000 | Swing seal torque before serial 5000 | torque | 210 | N·m | [1,5000) | procedure:replace-swing-seal |
:::

## PX-210 case bolt torque

:::meta
id: service-manual-px210#case-bolts
status: current
models: PX-210
:::

This excavator section covers PX-210 case bolt torque. It applies to the PX-210, serials 1 and above. The torque is 260 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:torque-case-bolts | Torque the case bolts | tool:torque-wrench | part:PX-1001 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:torque-wrench | Torque wrench |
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
| spec:px210-case-bolts | PX-210 case bolt torque | torque | 260 | N·m | [1,) | procedure:torque-case-bolts |
:::

## PX-210 return filter pressure

:::meta
id: service-manual-px210#return-filter
status: current
models: PX-210
:::

This excavator section covers PX-210 return filter pressure. It applies to the PX-210, serials 1 and above. The pressure is 900 kPa. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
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
| spec:px210-filter-pressure | PX-210 return filter pressure | pressure | 900 | kPa | [1,) | procedure:replace-return-filter |
:::

## PX-210 suction line pressure

:::meta
id: service-manual-px210#suction-line
status: current
models: PX-210
:::

This excavator section covers PX-210 suction line pressure. It applies to the PX-210, serials 1 and above. The pressure is 400 kPa. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::cause
| id | name | located_in | fixed_by |
| cause:aerated-suction-line | Aerated suction line | component:main-pump | procedure:bleed-suction-line |
:::

:::component
| id | name |
| component:main-pump | Main pump |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:bleed-suction-line | Bleed the suction line | tool:bleeder-bottle | part:PX-1002 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:bleeder-bottle | Bleeder bottle |
:::

:::parts
| id | name | superseded_by |
| part:PX-1002 | Suction hose | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::pressure
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-suction | PX-210 suction line pressure | pressure | 400 | kPa | [1,) | procedure:bleed-suction-line |
:::

## PX-210 relief pressure

:::meta
id: service-manual-px210#relief-valve
status: current
models: PX-210
:::

This excavator section covers PX-210 relief pressure. It applies to the PX-210, serials 1 and above. The pressure is 20000 kPa. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::symptom
| id | name | indicates |
| symptom:slow-cycle | Slow cycle | cause:weak-relief-spring |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:weak-relief-spring | Weak relief spring | component:main-pump | procedure:replace-relief-valve |
:::

:::component
| id | name |
| component:main-pump | Main pump |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-relief-valve | Replace the relief valve | tool:pressure-gauge | part:PX-1003 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:pressure-gauge | Pressure gauge |
:::

:::parts
| id | name | superseded_by |
| part:PX-1003 | Relief valve | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::pressure
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-relief | PX-210 relief pressure | pressure | 20000 | kPa | [1,) | procedure:replace-relief-valve |
:::

## PX-210 spool cap torque

:::meta
id: service-manual-px210#spool
status: current
models: PX-210
:::

This excavator section covers PX-210 spool cap torque. It applies to the PX-210, serials 1 and above. The torque is 45 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::cause
| id | name | located_in | fixed_by |
| cause:stuck-spool | Stuck spool | component:main-valve | procedure:free-spool |
:::

:::component
| id | name |
| component:main-valve | Main valve |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:free-spool | Free the spool | tool:spool-hook | part:PX-1006 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:spool-hook | Spool hook |
:::

:::parts
| id | name | superseded_by |
| part:PX-1006 | Spool | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-spool | PX-210 spool cap torque | torque | 45 | N·m | [1,) | procedure:free-spool |
:::

## PX-210 cylinder gland torque

:::meta
id: service-manual-px210#cylinder
status: current
models: PX-210
:::

This excavator section covers PX-210 cylinder gland torque. It applies to the PX-210, serials 1 and above. The torque is 280 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::cause
| id | name | located_in | fixed_by |
| cause:scored-cylinder-rod | Scored cylinder rod | component:cylinder | procedure:reseal-cylinder |
| cause:leaking-swivel | Leaking swivel | component:swing-motor | procedure:reseal-cylinder |
:::

:::component
| id | name |
| component:cylinder | Cylinder |
| component:swing-motor | Swing motor |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:reseal-cylinder | Reseal the cylinder | tool:seal-kit | part:PX-1007 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:seal-kit | Seal kit |
:::

:::parts
| id | name | superseded_by |
| part:PX-1007 | Cylinder seal | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-cylinder | PX-210 cylinder gland torque | torque | 280 | N·m | [1,) | procedure:reseal-cylinder |
:::

## PX-210 coolant cap pressure

:::meta
id: service-manual-px210#cooling-pack
status: current
models: PX-210
:::

This excavator section covers PX-210 coolant cap pressure. It applies to the PX-210, serials 1 and above. The pressure is 100 kPa. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::fault
| id | name | indicates |
| fault:E55 | E55 | cause:low-coolant |
:::

:::symptom
| id | name | indicates |
| symptom:warning-lamp | Warning lamp | cause:failing-thermostat |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:low-coolant | Low coolant | component:cooling-pack | procedure:service-cooling-pack |
| cause:plugged-radiator | Plugged radiator | component:cooling-pack | procedure:service-cooling-pack |
| cause:failing-thermostat | Failing thermostat | component:cooling-pack | procedure:service-cooling-pack |
:::

:::component
| id | name |
| component:cooling-pack | Cooling pack |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:service-cooling-pack | Service the cooling pack | tool:coolant-tester | part:PX-1011 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:coolant-tester | Coolant tester |
:::

:::parts
| id | name | superseded_by |
| part:PX-1011 | Thermostat | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::pressure
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-coolant | PX-210 coolant cap pressure | pressure | 100 | kPa | [1,) | procedure:service-cooling-pack |
:::

## PX-210 hose fitting torque

:::meta
id: service-manual-px210#hose
status: current
models: PX-210
:::

This excavator section covers PX-210 hose fitting torque. It applies to the PX-210, serials 1 and above. The torque is 70 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::symptom
| id | name | indicates |
| symptom:oil-at-joint | Oil at a joint | cause:cracked-hose |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:cracked-hose | Cracked hose | component:cylinder | procedure:replace-hose |
:::

:::component
| id | name |
| component:cylinder | Cylinder |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:replace-hose | Replace the hose | tool:hose-wrench | part:PX-1018 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:hose-wrench | Hose wrench |
:::

:::parts
| id | name | superseded_by |
| part:PX-1018 | Hose | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-hose | PX-210 hose fitting torque | torque | 70 | N·m | [1,) | procedure:replace-hose |
:::

## PX-210 injector torque

:::meta
id: service-manual-px210#injector
status: current
models: PX-210
:::

This excavator section covers PX-210 injector torque. It applies to the PX-210, serials 1 and above. The torque is 28 N·m. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::fault
| id | name | indicates |
| fault:E63 | E63 | cause:sticking-injector |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:sticking-injector | Sticking injector | component:engine | procedure:service-injectors |
:::

:::component
| id | name |
| component:engine | Engine |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:service-injectors | Service the injectors | tool:injector-socket | part:PX-1020 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:injector-socket | Injector socket |
:::

:::parts
| id | name | superseded_by |
| part:PX-1020 | Injector seal | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:px210-injector | PX-210 injector torque | torque | 28 | N·m | [1,) | procedure:service-injectors |
:::

## Ground strap

:::meta
id: service-manual-px210#ground-strap
status: current
models: PX-210
:::

This excavator section covers ground strap on the PX-210. No torque or pressure is stated here. Lock out the hydraulic circuit first. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::fault
| id | name | indicates |
| fault:E08 | E08 | cause:corroded-ground |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:corroded-ground | Corroded ground | component:electrical | procedure:repair-ground |
:::

:::component
| id | name |
| component:electrical | Electrical |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:repair-ground | Repair the ground strap | tool:multimeter | part:PX-1021 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:multimeter | Multimeter |
:::

:::parts
| id | name | superseded_by |
| part:PX-1021 | Ground strap | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Battery test

:::meta
id: service-manual-px210#battery-test
status: current
models: PX-210
:::

This excavator section covers battery test on the PX-210. No torque or pressure is stated here. Lock out the hydraulic circuit first. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::symptom
| id | name | indicates |
| symptom:hard-start | Hard start | cause:weak-battery |
:::

:::cause
| id | name | located_in | fixed_by |
| cause:weak-battery | Weak battery | component:electrical | procedure:test-battery |
:::

:::component
| id | name |
| component:electrical | Electrical |
:::

:::procedure
| id | name | requires_tool | uses_part | requires_safety |
| procedure:test-battery | Test the battery | tool:battery-tester | part:PX-1022 | safety:hydraulic-lockout |
:::

:::tools
| id | name |
| tool:battery-tester | Battery tester |
:::

:::parts
| id | name | superseded_by |
| part:PX-1022 | Battery lug | - |
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Jacking points

:::meta
id: service-manual-px210#jacking
status: current
models: PX-210
:::

This check is current. The excavator jacking points is for the PX-210. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Fluid level check

:::meta
id: service-manual-px210#fluid-level
status: current
models: PX-210
:::

This check is current. The excavator fluid level check is for the PX-210. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Engine belt inspection

:::meta
id: service-manual-px210#belt
status: current
models: PX-210
:::

This check is current. The excavator engine belt inspection is for the PX-210. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Lamp check

:::meta
id: service-manual-px210#lamps
status: current
models: PX-210
:::

This check is current. The excavator lamp check is for the PX-210. It does not set a torque or a pressure. Lock out the hydraulic circuit before you work. Synthetic Pampa Ironworks value. Do not use these values on a real machine.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::
