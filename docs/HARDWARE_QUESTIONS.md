# AgriGuardian — Hardware Questions & Unconfirmed Assumptions

Every unknown hardware detail is represented as a named configuration value rather than invented. Update this document as parts are confirmed and wired.

| ID | Category | Question / Unknown Detail | Current Default / Config Key | Status |
|---|---|---|---|---|
| HQ-01 | Controller | Exact ESP32 board variant (DevKit v1, ESP32-WROOM-32, ESP32-S3)? | `esp32dev` in `firmware/platformio.ini` | Unconfirmed |
| HQ-02 | AI SBC | Raspberry Pi model (Pi 4 / Pi 5 / RAM size) & OS version? | Linux SBC running Python 3.11/3.12 (`ai-service/`) | Unconfirmed |
| HQ-03 | Drive | Nominal battery voltage/chemistry (12 V / 24 V LiFePO4, Li-ion, SLA)? | Configurable voltage-to-% curve in `calibrations` (`battery_curve`); Low `30%`, Critical `15%` | Unconfirmed |
| HQ-04 | Drive | Steering architecture (differential/skid-steer 4WD vs Ackermann)? | Differential `linear` + `angular` command contract | Unconfirmed |
| HQ-05 | Drive | Motor driver model (H-bridge PWM+DIR, Cytron, BTS7960, ESC)? | Abstracted `IMotorDriver` interface; `ACTUATORS_ENABLED=0` | Unconfirmed |
| HQ-06 | Safety | Does the latching NC physical E-Stop include an auxiliary contact wired to an ESP32 sense GPIO? | `PIN_ESTOP_AUX_SENSE` placeholder (`config.h`); active-low/high flag | Unconfirmed |
| HQ-07 | RC Override | RC receiver output protocol (PWM channels, PPM, SBUS, iBUS)? | Abstracted `IRcReceiver` interface; override priority > App Manual | Unconfirmed |
| HQ-08 | Sensors | Obstacle sensor models, count, placement, and logic voltage (3.3 V vs 5 V level shifting)? | Front/rear/left/right slots; `obstacle_stop_cm` configurable | Unconfirmed |
| HQ-09 | Sensors | Ground clearance distance sensor model (ultrasonic, ToF, LiDAR)? | Configurable sensor driver & calibration offset | Unconfirmed |
| HQ-10 | Sensors | IMU model (MPU6050, BMI270, BNO055) and tilt threshold? | Abstracted `IImuDriver`; `max_tilt_deg` configurable | Unconfirmed |
| HQ-11 | Tank | Tank level sensor model (ultrasonic, float switches, pressure) for 20 L tank? | Configurable `tank_level` calibration; unknown/low blocks spraying | Unconfirmed |
| HQ-12 | Sprayer | Number of nozzles/valves, pump voltage/current, PWM speed control support? | `HW_SPRAY_PWM_ENABLED=false` (hidden/disabled unless true) | Unconfirmed |
| HQ-13 | Sprayer | Pump flow/pressure feedback sensor installed? | `HW_PUMP_FEEDBACK_ENABLED=false` (shows `"Not sensed"`) | Unconfirmed |
| HQ-14 | Weeder | Mechanical weeder motor type, blade RPM/interlock, and current sensor? | `HW_WEEDER_CURRENT_ENABLED=false` (shows `"Not available"`) | Unconfirmed |
| HQ-15 | Actuators | Four height actuators: feedback type (potentiometer vs encoder), stroke length, built-in end limits? | Range `300-450 mm` enforced; feedback & limit flags in `config.h` | Unconfirmed |
| HQ-16 | Optional | GPS module fitted? | `HW_GPS_ENABLED=false` (shows `"Not available"`) | Unconfirmed |
| HQ-17 | Optional | Smart BMS telemetry fitted (UART/CAN/I2C)? | `HW_BMS_ENABLED=false` (battery % marked `"Estimated"` from voltage) | Unconfirmed |
| HQ-18 | Optional | Solar current/power sensor (e.g., INA219/INA226) fitted? | `HW_SOLAR_CURRENT_ENABLED=false` (shows `"Not available"`) | Unconfirmed |
| HQ-19 | AI / Crop | Target crop & weed species list and sample field video / trained YOLO weights? | Safety-only person/animal model gate; `"No weed model loaded"` until trained weights exist | Unconfirmed |
| HQ-20 | Geometry | Physical camera-to-nozzle and camera-to-weeder longitudinal/lateral distances (mm)? | `calibrations` (`camera_nozzle`, `camera_weeder`) placeholders | Unconfirmed |
| HQ-21 | Power | Separate motor/pump/weeder battery rail or buck converter sizing & fuse ratings? | Required before powering real actuators (`docs/HARDWARE_INTEGRATION.md`) | Unconfirmed |
| HQ-22 | Mobile | Will Android APK be built locally (requires Android Studio + JDK) or PWA over LAN HTTPS only? | Both PWA + Capacitor configs provided in Phase 5 | Unconfirmed |
