# Agent Action Record: Fly.io deploy fix (8 December 2026)

**Accountable human:** Ron Bronson
**Agent:** Claude (cloud session)

## 1. Intent
The app deployed to Fly.io as `project-seven` would not load.

## 2. Action
Changed only `fly.toml`:
- **Port.** Fly sends traffic to port 8080 (`internal_port`), but the app listened on 8000. `abx.run` reads `ABX_PORT`, then `PORT`, then falls back to 8000, and Fly does not set `PORT`. Added `ABX_PORT = '8080'` and `ABX_HOST = '0.0.0.0'` under `[env]`.
- **Memory.** The image runs seven Python processes: the exchange router, five agency services and the gateway. Measured locally, they use about 435 MB together, so the 256 MB machine was running out of memory. Raised it to 1 GB.
- **Health check.** Added a check on `/api/v1/clients` with a 30 second grace period, since all seven processes take several seconds to start. It's the same path the Render blueprint uses.

Verified locally with `ABX_PORT=8080`: `/api/v1/clients` and the portal at `/` both return 200.

## 3. Judgment
Kept `min_machines_running = 0`, so the machine stops when idle and costs almost nothing. The first visit after a stop waits roughly 10 to 15 seconds while the processes start. Set it to 1 to keep the demo always warm, at the cost of a machine running all month.

## 4. Deviation
None. The fix was not tested on Fly itself, because this session has no Fly access.

## 5. Risk
If Fly still fails, the deploy log (Fly dashboard, Monitoring) will show whether the machine starts and whether the health check passes.

## 6. Next
Confirm the deploy on Fly after merge.

**Trace:** none reconciled; this record is from the session transcript.
