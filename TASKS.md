# ✅ Task Tracker — Traffic Optimization Dashboard

> Track progress on all features. Update checkboxes as you work through phases.
> See `PLAN.md` for full details on each task.

---

## 🚨 Phase 1 — Critical Bugs

| Status | ID | Task | File(s) |
|---|---|---|---|
| ✅ | 1.1a | Read `density` + `vehicles` in `/run_simulation` | `app.py` |
| ✅ | 1.1b | Map density to SUMO `--scale` (low=0.5, med=1.0, high=1.5) | `app.py`, `sumo_gym_env.py` |
| ✅ | 1.1c | Send density + vehicle count from frontend JS | `index.html` |
| ✅ | 1.2a | Add `id="resetBtn"` to "Start Over" button | `index.html` |
| ✅ | 1.2b | JS handler: reset metrics, chart, lights, cars, re-enable Run btn | `index.html` |
| ✅ | 1.3a | Register `SIGINT` handler in `app.py` for clean shutdown | `app.py` |
| ✅ | 1.3b | Wrap simulation loop in `try/finally` to guarantee `env.close()` | `app.py` |

---

## 🔴 Phase 2 — Live Dashboard

| Status | ID | Task | File(s) |
|---|---|---|---|
| ✅ | 2.1a | Add `/stream_simulation` SSE endpoint to Flask | `app.py` |
| ✅ | 2.1b | SSE yields per-step JSON: step, progress, tl_phases, queues, wait, throughput | `app.py` |
| ✅ | 2.1c | Replace `fetch` with `EventSource` in frontend JS | `index.html` |
| ✅ | 2.2a | Remove hardcoded `active-green`/`active-red` from `.traffic-light` divs | `index.html` |
| ✅ | 2.2b | JS `updateTrafficLights(tl_phases)` — toggle classes per light state | `index.html` |
| ✅ | 2.2c | Map 6 SUMO TL IDs → 4 visual TL positions (N/S/E/W) | `index.html` |
| ✅ | 2.3a | Add `.car-paused { animation-play-state: paused; }` CSS class | `styles.css` |
| ✅ | 2.3b | JS `updateCarStates(tl_phases)` — pause horizontal cars on red, vertical on red | `index.html` |
| ✅ | 2.4a | Add `id` to all AI panel elements (phase-label, phase-timer, queue-ns, queue-ew, ai-action) | `index.html` |
| ✅ | 2.4b | Update AI panel elements from SSE event data | `index.html` |
| ✅ | 2.5a | Build rolling `waitHistory[]` array (last 6 values) | `index.html` |
| ✅ | 2.5b | Re-render bar heights dynamically from `waitHistory` on each SSE event | `index.html` |

---

## 🟡 Phase 3 — UX Polish

| Status | ID | Task | File(s) |
|---|---|---|---|
| ✅ | 3.1 | Add `id="vehicles-in-range"` to stat pill span, update from SSE | `index.html` |
| ✅ | 3.2a | Add progress bar HTML element below hero button | `index.html` |
| ✅ | 3.2b | Add `.progress-bar` / `.progress-fill` CSS with transition | `styles.css` |
| ✅ | 3.2c | Update progress bar width from SSE `progress` field | `index.html` |
| ✅ | 3.3a | Add Run History section HTML (collapsible table) | `index.html` |
| ✅ | 3.3b | Append each completed run row (timestamp, avg_wait, throughput) | `index.html` |
| ✅ | 3.3c | Style history table | `styles.css` |

---

## 🟢 Phase 4 — Optional / Future

| Status | ID | Task | File(s) |
|---|---|---|---|
| ✅ | 4.1 | Add car-5 to car-8 animated vehicles, show/hide by density | `index.html`, `styles.css` |
| ✅ | 4.2 | Baseline comparison mode (PPO vs. random) side-by-side | `app.py`, `index.html` |
| ✅ | 4.3 | Export results to CSV from dashboard | `app.py`, `index.html` |
| ✅ | 4.4 | Dark mode toggle | `styles.css`, `index.html` |

---

## 📊 Progress Summary

| Phase | Total | Done | Remaining |
|---|---|---|---|
| Phase 1 — Critical | 7 | 7 | 0 |
| Phase 2 — Live Dashboard | 12 | 12 | 0 |
| Phase 3 — UX Polish | 7 | 7 | 0 |
| Phase 4 — Optional | 4 | 4 | 0 |
| **Total** | **30** | **30** | **0** |

---

## 🔑 Legend

| Symbol | Meaning |
|---|---|
| ⬜ | Not started |
| 🔄 | In progress |
| ✅ | Complete |
| ❌ | Blocked / skipped |
