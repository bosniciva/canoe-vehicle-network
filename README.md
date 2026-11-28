# Vehicle Network Platform (CANoe)

A virtual vehicle built in Vector CANoe. CAN, LIN, FlexRay and Automotive Ethernet run side by side, connected by a Gateway ECU written in CAPL. A Control Panel drives the vehicle and a Display Panel shows the state of each network live.

Built as a university project for a Vehicle Network Interfaces course.

## Features

- **Gateway routing** between four networks
- **Restbus simulation** with CAPL nodes for ECUs that don't exist physically
- **Control and Display panels** for interaction and monitoring
- **Ethernet diagnostics** over UDP
- **Six automated test cases** with test reports
- **Python script** that runs the whole test cycle
- **Security demo:** UDP flooding with a rate-limiting countermeasure

## Gateway routing

| From | To | Signal |
|---|---|---|
| CAN | LIN | SeatPositionRequest, SeatHeatingRequest |
| LIN | CAN | SeatPositionFeedback |
| CAN | FlexRay | VehicleSpeed |
| Ethernet | CAN | DiagnosticCommand |

## CAPL nodes

| File | Role |
|---|---|
| `Gateway.can` | Routing, diagnostic responses, ignition-off resets, rate limiter |
| `Dashboard.can` | Links engine and vehicle speed, locks controls while ignition is off |
| `SeatSlave.can` | LIN seat slave that reports the seat position back |
| `Tester.can` | Ethernet diagnostic tester |
| `Attacker.can` | UDP flood generator for the security demo |
| `VehicleTests.can` | Test cases TC01 to TC06 |

## Project structure

```
Config/          CANoe configuration (VehiclePlatform.cfg)
Databases/       DBC, LDF, FIBEX and ARXML files
CAPL/            ECU simulation nodes
Panels/          Control and Display panels
Python/          RunProject.py
Tests/           Test environment and reports
```

## Requirements

- Windows with Vector CANoe, licensed for CAN, LIN, FlexRay and Ethernet
- Python, for the automation script

## Getting started

1. Open `Config/VehiclePlatform.cfg` in CANoe and start the measurement.
2. Open the Control Panel and Display Panel.
3. Press **Ignition On**. Most controls stay locked until the ignition is on; headlights and door lock always work.

Engine speed and vehicle speed are linked, so moving either slider updates the other:

```
engine speed [rpm] = 800 + 30 × vehicle speed [km/h]
```

When the ignition goes off, seat heating, seat ventilation and brake pressure reset to zero. Seat position and steering angle keep their values.

### Diagnostics over Ethernet

**Send Diagnostic Request** sends request `1` over UDP to the Gateway (port 40001). The Gateway replies with `request + 0x40` (here `65`) and forwards the request to CAN as `DiagnosticCommand`.

## Tests

| Test | Checks |
|---|---|
| TC01 | Ignition updates EngineState |
| TC02 | Engine and vehicle speed follow each other |
| TC03 | CAN → Gateway → LIN routing |
| TC04 | LIN → Gateway → CAN routing |
| TC05 | FlexRay BrakePressure value (BrakeFrame is checked manually in the Trace window) |
| TC06 | Ethernet diagnostic request, response and CAN forwarding |

Run them from the CANoe Test Setup window (start the `VehicleTests` module), or close CANoe and run:

```
cd Python
python RunProject.py
```

The script opens CANoe, loads the configuration, runs the tests, saves a time-stamped report to `Tests/Reports`, then stops the measurement and closes CANoe.

## Security demo: Ethernet flooding

This runs entirely inside the CANoe simulation.

**Goal:** flood the Gateway's diagnostic UDP port to push traffic onto internal networks and disrupt diagnostics.

**Run it:** with the ignition on, press **Start Flood**. The Attacker sends 2000 packets in about 10 seconds. **Stop Flood** ends it early.

| Rate limiter | Result |
|---|---|
| Off | About 2000 commands reach CAN as `DiagCommand` (0x7E0) |
| On | About 50 commands reach CAN |

**Observations**

- The Gateway does not authenticate senders, so any Ethernet node can inject diagnostic commands into CAN.
- Other CAN messages kept working, since 0x7E0 has lower priority than IDs such as EngineData (0x100).
- LIN and FlexRay were not affected.

**Limitation:** the rate limiter drops any request arriving less than 200 ms after the last accepted one. It checks timing only, so the real Tester is usually blocked during a flood too. A proper fix would accept only authenticated requests.