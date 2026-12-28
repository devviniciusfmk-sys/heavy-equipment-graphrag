---
id: bulletin-px210-sb12
kind: service_bulletin
title: Pampa Ironworks PX-210 excavator service bulletin
revision: SB-12
effective: 2026-06-15
access: dealer
---

> Synthetic Pampa Ironworks data. Do not use these values on a real machine.

## Swing seal torque bulletin

:::meta
id: bulletin-px210-sb12#swing-seal-torque
status: current
models: PX-210
:::

This bulletin replaces the swing seal torque for PX-210 serials 5000 and above. The torque is 245 N·m. The swing seal kit chain is PX-7731-A, then PX-7731-B, then PX-7731-C. The superseded manual listed a different torque.

:::applies
PX-210 [1,)
:::

:::parts
| id | name | superseded_by |
| part:PX-7731-A | Swing seal kit A | part:PX-7731-B |
| part:PX-7731-B | Swing seal kit B | part:PX-7731-C |
| part:PX-7731-C | Swing seal kit C | - |
:::

:::torque
| id | name | quantity | value | unit | serials | procedure |
| spec:swing-torque-from-5000 | Swing seal torque from serial 5000 | torque | 245 | N·m | [5000,) | procedure:replace-swing-seal |
:::

## Cool-down before service

:::meta
id: bulletin-px210-sb12#cool-down
status: current
models: PX-210
:::

The excavator handover records shutdown time and identifies the hydraulic service ticket linked to the cooling period.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Shop housekeeping

:::meta
id: bulletin-px210-sb12#housekeeping
status: current
models: PX-210
:::

Used excavator seals go in the tray identified by the swing-motor work order, with the kit revision recorded beside the tray label.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Leak check at idle

:::meta
id: bulletin-px210-sb12#leak-check
status: current
models: PX-210
:::

The excavator leak record distinguishes fresh oil around the swing-motor housing from oil already present on the lower deck.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::

## Service record

:::meta
id: bulletin-px210-sb12#service-record
status: current
models: PX-210
:::

For the excavator swing seal, the service record links the machine serial, fitted kit revision and bulletin revision.

:::applies
PX-210 [1,)
:::

:::safety
| id | name |
| safety:hydraulic-lockout | Hydraulic lockout |
:::
