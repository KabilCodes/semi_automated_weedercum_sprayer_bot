# AgriGuardian — Progress Log

## Phase Status Overview

| Phase | Scope | Status |
|---|---|---|
| Planning | Implementation plan & open hardware questions | **APPROVED** (2026-12-23) |
| Phase 1 | Rules, repo scaffold, design system, responsive shell, SQLite/Alembic (15 tables), auth/RBAC, user management | **DONE** |
| Phase 2 | Message contract, simulator, transport abstraction, safety engine, E-stop, control lock, WebSocket | **DONE (DEMO IN-PROCESS)** — MQTT real-broker transport pending Phase 4 |
| Phase 3 | All 10 pages connected end-to-end, demo fault injection, CSV/PDF reports, Windows scripts | **DONE (READY FOR REVIEW)** |
| Phase 4 | AI service, ESP32 firmware + native safety tests, mock MQTT devices | Pending |
| Phase 5 | PWA/Capacitor, HTTPS LAN setup, Playwright E2E, full docs & test report | Pending |

## Demo Startup Fix & Full Interactive Verification (2026-12-23)
- **Root cause of `"This site can't be reached"`:** Ports `5173` and `8000` had zero listening processes after the previous server restart stopped both background tasks, and no `start-demo.bat` / `start-demo.ps1` launcher existed yet. Windows Firewall also lacks an inbound allow rule for TCP `5173` (instructions printed by launcher).
- **Fixes & additions:**
  - Added versioned `contracts/` v1.0.0 JSON Schemas (`common`, `telemetry`, `cmd`, `cmd_ack`, `estop_state`) + `simulator/physics.py` (starting at battery 78%, solar charging 148 W, tank 14/20 L, clearance 375 mm, speed 0, mode IDLE; all 12 safety interlocks + anti-replay) + `simulator/camera_sim.py` (Pillow MJPEG stream watermarked `SIMULATED`).
  - Added `backend/app/services/robot_runtime.py`, `control_lock.py`, `camera_ticket.py`, `api/v1/robots.py`, `camera.py`, `reports.py` (single-source CSV + ReportLab PDF), `demo.py` (`403` in hardware mode), and `api/ws.py` (authenticated WebSocket).
  - Added idempotent `backend/scripts/seed_demo.py` (refuses hardware mode): seeds `admin@demo.local`, `operator@demo.local`, `viewer@demo.local` (`Demo@12345`), robot `agri-01`, and 30 days of `source="simulated"` history. Second run confirmed `+0 accounts, +0 daily summaries, +0 alerts`.
  - Connected all 10 frontend pages live with `Recharts` trend/report charts, `DemoFaultDrawer` (all 8 scenarios), `ConfirmSafetyDialog`, `CommandStatusPill`, `SimulatedCameraFeed`, demo-only Login accounts card, and `E-STOP` + confirmed `Reset E-Stop to IDLE`.
  - Bound both backend and Vite dev server to `0.0.0.0` (with `/api` + `/ws` Vite proxy) for phone Wi-Fi access (`http://10.10.188.190:5173`).
  - Created `scripts/start-demo.ps1` and root `start-demo.bat`.
- **Evidence:**
  - `pytest -v`: **13 passed, 2 warnings** (12.03s).
  - `tsc -b && vite build`: **passed**; `vitest run`: **8 passed**.
  - Fresh `start-demo.bat -NoBrowser -NoPause`: migrated 15 tables, seeded 3 demo accounts + 30 days (`+0` on re-run), bound `0.0.0.0:8000` & `0.0.0.0:5173`, both responded HTTP 200.
  - Browser verification across `1440×900` and `360×800`: **0 console errors**, **0 failed HTTP requests**, all 10 pages + interactive buttons + `Empty Tank` spray interlock + `400 mm` smooth lift + `450 mm` confirm modal + CSV/PDF downloads + `E-STOP` confirmed & Reset passed.

## Phase 1 Deliverables Completed
- Workspace rules saved to `.agents/rules/agriguardian.md` (Section 8 safety rules + Section 3 data-honesty rules).
- `.gitignore`, `.env.example`, local `.env` (random generated `JWT_SECRET_KEY`), and `docs/HARDWARE_QUESTIONS.md`.
- `backend/` (`requirements.in`, pinned `requirements.lock`, `pyproject.toml`, SQLite WAL + FK PRAGMAs):
  - All 15 SQLAlchemy tables + Alembic migration `fb4fdf62fd9a_initial_15_tables.py` (with `CHECK` constraints on `source`, `role`, `robot_mode`, `lifecycle`, `clearance 300–450 mm`, `battery` thresholds).
  - Argon2id password hashing, 15-min JWT access tokens, rotating opaque refresh tokens (SHA-256 hashed, family reuse revocation, HttpOnly web cookie + opt-in `X-Client-Type: mobile` header), sliding-window IP/email rate limiting + account lockout, single-use expiring password reset tokens (console delivery when SMTP unset, no token leaked in API response).
  - RBAC (`admin`, `operator`, `viewer`; public registration forced to `viewer`), Admin user management + audit log endpoints, last-active-admin protection, honest Phase 1 `/api/v1/health` and `503 NOT_SENT_OFFLINE` E-Stop endpoint.
  - `scripts/create_admin.py` (no default password).
- `frontend/` (`package.json`, `package-lock.json`, Tailwind v4 `@tailwindcss/vite`, TypeScript strict mode):
  - Design system tokens (`#0F3D2E`, `#3FA66B`, `#F4F6F5`, reserved red/amber), WCAG AA contrast, >=48px touch targets, reduced-motion CSS, non-color-only `StateBadge`/`SourceBadge`/`FreshnessChip`/`LinkTriad`.
  - Responsive `AppShell` (desktop collapsible sidebar, tablet rail, phone bottom nav `Home`/`Live`/`Detect`/`Control`/`More` + sheets), persistent `ModeBanner`, fixed `FixedEstop` (read-only for Viewer, honest offline response for Admin/Operator).
  - Auth pages (`Login`, `Register`, `ForgotPassword`, `ResetPassword`), `Dashboard`, `Settings` (Hardware flags, ESP32 AP Wi-Fi guidance without password storage, configurable server URL, Admin user management + audit logs), and honest disconnected operational panels for `/live`, `/detect`, `/sprayer`, `/weeder`, `/clearance`, `/battery`, `/reports`.

## Phase 1 Verification Evidence
- **Alembic migration:** `alembic upgrade head` succeeded (15 tables created); `test_alembic_upgrade_downgrade_and_constraints` verified upgrade, `CHECK` constraints, and downgrade.
- **Backend pytest (`backend/.venv`):** **10 passed, 2 warnings** (6.98s) — includes `.local` email fix caught during browser testing (`auth.py`).
- **Frontend build:** `tsc -b && vite build` exited `0` (`dist/assets/index-j89N_Dn7.css` 23.18 kB, `index-C270MtNh.js` 570.16 kB).
- **Frontend Vitest:** **8 passed** (2 test files, 4.55s).
- **Browser inspection:** Visited `http://127.0.0.1:5173`. Caught and fixed `.local` domain rejection by `EmailStr` and initial unauthenticated refresh 401 console noise. Post-fix authenticated Dashboard, E-Stop click, Settings, `/live`, `/detect`, `768×1024`, and `360×800` screenshots are **NOT YET COMPLETED** because the user took over the browser tab ("Stop").

## Notes / Cleanup Pending
- Temporary verification admin `verify@agriguardian.local` currently exists in local `backend/data/agriguardian.db` while the dev servers are running for user inspection. Remove `backend/data/agriguardian.db` (or deactivate/replace via `scripts/create_admin.py`) once done testing.
- Minor cleanup item for Phase 2: silence the 2 Alembic `path_separator` deprecation warnings in `alembic.ini` / test config.
