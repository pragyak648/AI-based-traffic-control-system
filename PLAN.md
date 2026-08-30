# 🚦 Autonomous Traffic Optimization — Feature Fix Plan

> Full audit of the dashboard + backend. Every broken, static, or missing feature is catalogued below with a fix description, grouped by priority.

---

## 🔍 Feature Audit

| # | Feature | Status | Notes |
|---|---|---|---|
| 1 | Flask serves `index.html` | ✅ Working | Correct |
| 2 | `/run_simulation` POST API | ✅ Working | Returns `avg_wait` + `throughput` |
| 3 | PPO model loads + runs | ✅ Working | Lazy-loaded, model exists in `/models` |
| 4 | Vehicle count input → simulation | ❌ Broken | Sent in request body but **never used** in SUMO |
| 5 | Traffic density selector | ❌ Broken | Value read in HTML but **never sent to backend** |
| 6 | "Start Over" button | ❌ Broken | No `id`, no click handler — does nothing |
| 7 | Traffic lights change state | ❌ Static | Hardcoded `active-green`/`active-red` CSS — never updates |
| 8 | Cars stop at red lights | ❌ Missing | Pure CSS loop animations — drive through all lights |
| 9 | AI Panel → "Current Phase" | ❌ Fake | Hardcoded "North-South Green", never updated |
| 10 | AI Panel → "Phase Timer" | ❌ Fake | Hardcoded "00:14s remain", never updated |
| 11 | AI Panel → Queue Lengths | ❌ Fake | Hardcoded "12/8" and "24/18", never updated |
| 12 | AI Panel → "Action Taken" | ❌ Fake | Hardcoded "Switch to East-West Green", never updated |
| 13 | Waiting Time Trend Chart | ❌ Static | Hardcoded bar heights in HTML, never updated |
| 14 | "Vehicles in Range" pill | ❌ Fake | Hardcoded "42", never updated |
| 15 | Simulation progress indicator | ❌ Missing | No progress bar — button just says "Running..." |
| 16 | SUMO crash on Ctrl+C | ❌ Bug | Fortran runtime error (code 200) on KeyboardInterrupt |

---

## 🚨 Priority 1 — Critical Bugs

> These make features completely non-functional. Fix first.

---

### 1.1 — Vehicle Count & Density Not Passed to SUMO

**What's wrong:**
- The frontend sends `{ vehicles: 150 }` to `/run_simulation`
- `app.py` reads `vehicle_count` from the request but **never passes it to `SumoGymEnv`**
- The density radio buttons are never read or submitted

**Fix:**
- Read `density` (low/medium/high) from request JSON
- Map density to a SUMO `--scale` factor: `low=0.5`, `medium=1.0`, `high=1.5`
- Pass `scale` into SUMO via `traci.start()` arguments
- Read `vehicles` and pass as `max_vehicles` cap to the env config

**Files to change:** `app.py`, `sumo_gym_env.py`, `index.html`

---

### 1.2 — "Start Over" Button Does Nothing

**What's wrong:**
- The button has no `id` and no JavaScript event listener

**Fix:**
- Add `id="resetBtn"` to the button
- JS handler: reset all metric values to `—`, reset chart bars, restore traffic lights to default state, reset car animations, re-enable the Run button

**Files to change:** `index.html`

---

### 1.3 — SUMO Crashes on Ctrl+C (App Shutdown)

**What's wrong:**
- Stopping `app.py` with `Ctrl+C` causes a Fortran runtime abort (error 200) from SUMO's internal process
- The SUMO subprocess is not cleanly terminated before Python exits

**Fix:**
- Register `signal.signal(signal.SIGINT, handler)` in `app.py`
- Handler calls `traci.close()` + `sys.exit(0)` gracefully
- Wrap every simulation run in `try/finally` to guarantee `env.close()` runs

**Files to change:** `app.py`

---

## 🔴 Priority 2 — Live Dashboard (All Static Data)

> The entire dashboard is fake/static. This is the biggest phase.

---

### 2.1 — Streaming API (SSE) for Real-Time Updates

**What's wrong:**
- The `/run_simulation` endpoint runs the full ~900-step simulation and only returns one final JSON at the end
- The dashboard cannot update anything live because it only gets one response

**Fix:**
- Add a new `/stream_simulation` endpoint using Flask's **Server-Sent Events (SSE)**
- Each event yields a JSON snapshot every N steps:
  ```json
  {
    "step": 50,
    "progress": 22,
    "tl_phases": { "10225596880": 0, "10290823148": 2 },
    "avg_wait": 12.4,
    "throughput": 42,
    "queue_ns": 8,
    "queue_ew": 14,
    "vehicle_count": 67,
    "action": "East-West Green"
  }
  ```
- Frontend listens with `EventSource`
- Final event signals simulation complete

**Files to change:** `app.py`, `index.html`

---

### 2.2 — Traffic Lights Must Change Based on Simulation Data

**What's wrong:**
- The four `.traffic-light` divs have hardcoded CSS classes (`active-green`, `active-red`) that never change

**Fix:**
- Remove hardcoded `active-green`/`active-red` from HTML
- JS function `updateTrafficLights(tl_phases)`:
  - Even phase index → `active-green`
  - Odd phase index → `active-red` (or yellow transition)
- Map the 6 simulation TL IDs to the 4 visual TL positions (N, S, E, W)

**Files to change:** `index.html`, `styles.css`

---

### 2.3 — Cars Must Stop at Red Lights

**What's wrong:**
- `@keyframes driveRight`, `driveLeft`, `driveUp` loop forever regardless of light state
- Cars fly through red lights constantly

**Fix:**
- Add CSS class `.car-paused { animation-play-state: paused; }`
- JS function `updateCarStates(tl_phases)`:
  - If horizontal light is RED → pause `car-1`, `car-2`, `car-3`
  - If vertical light is RED → pause `car-4`
  - Resume when light turns GREEN

**Files to change:** `index.html`, `styles.css`

---

### 2.4 — AI Panel Must Show Live Values

**What's wrong:**
- "Current Phase", "Phase Timer", "Queue Length (N/S)", "Queue Length (E/W)", "Action Taken" are all hardcoded text

**Fix:**
- Add `id` attributes: `id="phase-label"`, `id="phase-timer"`, `id="queue-ns"`, `id="queue-ew"`, `id="ai-action"`
- Update these from SSE event data in JS on every step

**Files to change:** `index.html`

---

### 2.5 — Trend Chart Must Update from Real Data

**What's wrong:**
- Bar heights are inline hardcoded `style="height: 70%;"` etc., never change

**Fix:**
- Maintain a `waitHistory[]` rolling array (last 6 `avg_wait` values)
- On each SSE event, push new `avg_wait` to history
- Re-render bar heights as percentages relative to max in the array
- Animate transitions with CSS `transition: height 0.3s`

**Files to change:** `index.html`

---

## 🟡 Priority 3 — UX Polish

---

### 3.1 — "Vehicles in Range" Must Be Live

**What's wrong:** Shows hardcoded "42" always.

**Fix:** Add `id="vehicles-in-range"` to the span, update from SSE `vehicle_count` field.

**Files to change:** `index.html`

---

### 3.2 — Add Simulation Progress Bar

**What's wrong:** Simulation takes 60–90s with no progress indication other than "Running...".

**Fix:**
- Add `<div class="progress-bar">` below the hero button
- SSE events include `"progress": 0..100` (step / max_steps × 100)
- JS updates bar width on each event

**Files to change:** `index.html`, `styles.css`

---

### 3.3 — Run History Log

**What's wrong:** Each run overwrites results — no record of previous runs.

**Fix:**
- Add a collapsible "Run History" section below the chart
- Each completed run appends a row: timestamp | avg_wait | throughput

**Files to change:** `index.html`, `styles.css`

---

## 🟢 Priority 4 — Optional Enhancements (Future)

| # | Enhancement |
|---|---|
| 4.1 | More animated vehicles (car-5 to car-8) shown/hidden based on density |
| 4.2 | Baseline comparison mode (PPO vs. random actions side-by-side) |
| 4.3 | Export results to CSV from the dashboard |
| 4.4 | Dark mode toggle |

---

## 📋 Execution Phases

```
Phase 1 — Critical Bugs (1 session)
  ├── 1.1 Vehicle count + density → SUMO
  ├── 1.2 Start Over button
  └── 1.3 Ctrl+C graceful shutdown

Phase 2 — Live Dashboard (1–2 sessions)
  ├── 2.1 SSE streaming endpoint
  ├── 2.2 Traffic lights animate
  ├── 2.3 Cars stop at red
  ├── 2.4 AI Panel live values
  └── 2.5 Trend chart live data

Phase 3 — UX Polish (1 session)
  ├── 3.1 Vehicle count pill
  ├── 3.2 Progress bar
  └── 3.3 Run history log

Phase 4 — Optional (Future)
  ├── 4.1 More vehicles by density
  └── 4.2 Baseline comparison
```
