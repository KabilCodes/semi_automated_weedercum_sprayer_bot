---
description: AgriGuardian mandatory safety interlock rules (Section 8) and data-honesty rules (Section 3). Always follow in every session.
alwaysApply: true
---

# AgriGuardian Safety & Data-Honesty Rules

> **Prototype Disclaimer:** AgriGuardian is a college agricultural robotics prototype, **not** a certified safety-rated control system. Physical hardware **must** include an independent, hardwired, normally closed (NC) latching emergency-stop circuit cutting power to drive motors, weeder, pump, and height actuators regardless of software state.

## Mandatory Safety Rules (Section 8)

The **ESP32 firmware is the final safety authority**. Server and UI checks are extra layers, never the only protection.

1. **Boot and reset:** All actuator outputs start OFF. Never auto-resume motion, spraying, weeding, or clearance adjustment after boot, reset, or reconnect.
2. **Connection loss:** ESP32 stops drive, weeder, pump, and actuators autonomously on lost heartbeat (600 ms timeout) or lost MQTT link. The app disables motion and spray controls and displays a full-width warning. After reconnect, the operator must explicitly re-enable.
3. **Emergency stop (E-Stop):** One tap, no confirmation dialog, fixed on every authenticated screen (Admin and Operator; Viewer is strictly read-only). Display states honestly:
   - `REQUESTED` -> `CONFIRMED` **only** after the ESP32/robot reports the latched state via `estop/state`.
   - `NOT CONFIRMED` after 1.0 s with: `"Press the physical stop button on the robot."` Keep retrying while unconfirmed. Never display optimistic success.
   - When offline: state clearly that the command could not be sent and advise pressing the physical stop button.
4. **Reset after E-Stop:** Separate action requiring confirmation dialog, physical button confirmed released, and zero active faults. Returns to `IDLE` with all outputs OFF.
5. **Confirmations required:** Enabling `AUTO` mode, starting the weeder, starting manual spraying, large clearance changes (`> 30 mm`), calibration, and `DEMO` / `REAL HARDWARE` mode switching.
6. **Spray interlock:** Block on emergency stop, fault, stale sensor data, lost link, low or unknown tank level, person or animal detected, or excessive tilt. In `AUTO` mode also require a fresh weed detection above threshold inside the calibrated spray zone.
7. **Weeder interlock:** Block on emergency stop, fault, lost link, person or animal detected, excessive tilt, stale data, or clearance adjustment in progress.
8. **Obstacles:** Stop forward or reverse motion within configured obstacle distance. Automatic avoidance may use only directions with healthy working sensors; otherwise stop and ask the operator.
9. **Ground clearance:** Enforce `300-450 mm` in app, server, and firmware. Adjust only while stationary with the weeder OFF. Move the four actuators in synchronised small steps; stop on height mismatch, tilt, timeout, missing feedback, or limit fault.
10. **Command priority:** `physical NC E-Stop > software E-Stop > RC transmitter override > app manual > automatic`. Any manual or RC input immediately ends `AUTO` mode.
11. **AI failure or stale frames:** Immediately end automatic spraying and weeding.
12. **Audit log:** Record user, command, result, reason, and UTC timestamp for all control, auth, safety, and configuration actions.
13. **No unverified defaults:** Do not invent hardware details, pin numbers, sensor models, AI accuracy, or test results. Keep unknown hardware in `docs/HARDWARE_QUESTIONS.md` and configurable headers/flags. Ship ESP32 firmware with all actuators **disabled by default**.
14. **Commands are ephemeral:** Command MQTT topics are never retained, never queued for later delivery, and never replayed after reconnect. Never cache live telemetry or queue control commands in the PWA service worker.

## Mandatory Data-Honesty Rules (Section 3)

1. **`DEMO MODE` vs `REAL HARDWARE MODE`:** Server-configured only. Switching requires an Admin, confirmation, a confirmed stopped robot, and clears all live state.
2. **Persistent mode banner:** Every screen displays an unmissable banner indicating current mode (amber for `DEMO MODE`).
3. **Strict source tagging:** Every telemetry, detection, event, alert, command, and history record carries `source: "simulated" | "hardware"`. Reports and exports **never** mix sources and always print the source.
4. **Never fabricate in real mode:** In `REAL HARDWARE` mode, **never** fall back to simulated data, placeholder frames, or synthetic numbers. Missing values render `"No data"`; stale values render `"Stale (last seen HH:MM:SS)"`.
5. **Optional hardware honesty:** Unfitted/disabled optional hardware renders `"Not available"` (or `"Not sensed"` where pump/actuator feedback is absent). Never invent solar power, battery health, or GPS position.
6. **Estimated values:** Label voltage-derived battery %, remaining runtime, and calculated spray volume as `"Estimated"` together with the estimation method.
7. **Weeding metrics separation:** Keep `"Weeding actions performed"` strictly separate from `"Weeds verified removed"`. Show verified removal only when a follow-up camera check confirms it.
8. **Robot-reported mode:** Display the operating mode the robot actually reports (`IDLE`, `MANUAL`, `AUTO`, `ESTOPPED`, `FAULT`), never optimistically displaying the requested mode.
9. **AI weed model honesty:** If no weed model is loaded, display `"No weed model loaded"` and keep automatic spraying/weeding disabled. Never pass off a generic pretrained model as a weed detector (safety-only person/animal detection is permitted).
10. **No dead controls or placeholders:** No TODOs, dead buttons, empty handlers, or "coming soon" pages. Never claim a test passed if it was not executed; mark physical hardware checks as `NOT TESTED` until verified on hardware.
