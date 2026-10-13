import os
import sys
import json
import signal
import time
import numpy as np
from flask import Flask, jsonify, request, send_from_directory, Response
from flask_cors import CORS
from stable_baselines3 import PPO
import traci

from sumo_gym_env import SumoGymEnv, CONFIG, RL_CONTROLLED_TLS

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "models", "ppo_sumo_v5_final.zip")

# ── Density & Vehicle Count → SUMO scale mapping ────────
DENSITY_SCALE = {
    "low":    0.5,
    "medium": 1.0,
    "high":   1.5,
}

DENSITY_MULTIPLIER = {
    "low":    0.6,
    "medium": 1.0,
    "high":   2.2,
}

def compute_scale(density="medium", vehicle_count=150):
    """
    Compute SUMO --scale factor based on requested density and vehicle count.
    Baseline routes.xml contains 100 vehicle trips.
    """
    mult = DENSITY_MULTIPLIER.get(str(density).lower(), 1.0)
    try:
        vc = float(vehicle_count)
    except (ValueError, TypeError):
        vc = 150.0

    # Base scale from vehicle count (100 baseline trips)
    base_factor = vc / 100.0
    scale = base_factor * mult

    # Clamp scale between 0.3 (very light) and 6.0 (very dense)
    return round(float(np.clip(scale, 0.3, 6.0)), 2)

# ── Phase label mapping ───────────────────────────────
PHASE_LABELS = {
    0: "North-South Green",
    1: "North-South Yellow",
    2: "East-West Green",
    3: "East-West Yellow",
}

app = Flask(__name__)
CORS(app)

model = None


# ── Graceful shutdown handler (Task 1.3a) ──────────────
def graceful_shutdown(signum, frame):
    """Cleanly close any running SUMO process before exiting."""
    print("\n[STOP] Shutting down gracefully...")
    try:
        if traci.isLoaded():
            traci.close()
    except Exception:
        pass
    sys.exit(0)

signal.signal(signal.SIGINT, graceful_shutdown)
try:
    signal.signal(signal.SIGTERM, graceful_shutdown)
except (OSError, ValueError):
    pass  # SIGTERM not fully supported on Windows in all contexts


# ── Model loader ───────────────────────────────────────
def load_model_if_needed():
    global model
    if model is None:
        if not os.path.exists(MODEL_PATH):
            return False, f"Model file not found at '{MODEL_PATH}'. Please run 'python train_ppo.py' to train and save the model first."
        try:
            model = PPO.load(MODEL_PATH)
        except Exception as e:
            return False, f"Failed to load model: {str(e)}"
    return True, None


# ── Static file routes ─────────────────────────────────
@app.route("/")
def serve_index():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/<path:filename>")
def serve_static(filename):
    return send_from_directory(BASE_DIR, filename)


# ── Helper: get queue lengths per direction ────────────
def get_queue_lengths_by_direction(conn):
    """Compute approximate queue lengths for N/S and E/W directions."""
    queue_ns = 0
    queue_ew = 0
    count_ns = 0
    count_ew = 0

    try:
        for tl_id in RL_CONTROLLED_TLS:
            try:
                lanes = list(set(conn.trafficlight.getControlledLanes(tl_id)))
                for lane in lanes:
                    halting = conn.lane.getLastStepHaltingNumber(lane)
                    # Determine direction from lane shape
                    try:
                        shape = conn.lane.getShape(lane)
                        if len(shape) >= 2:
                            dx = abs(shape[-1][0] - shape[0][0])
                            dy = abs(shape[-1][1] - shape[0][1])
                            if dy > dx:
                                queue_ns += halting
                                count_ns += 1
                            else:
                                queue_ew += halting
                                count_ew += 1
                        else:
                            queue_ew += halting
                            count_ew += 1
                    except:
                        queue_ew += halting
                        count_ew += 1
            except:
                continue
    except:
        pass

    return (
        round(queue_ns / max(count_ns, 1), 1),
        round(queue_ew / max(count_ew, 1), 1)
    )


# ── Helper: describe the AI action ────────────────────
def describe_action(actions, tl_ids):
    """Generate a human-readable description of the PPO action."""
    if actions is None or len(actions) == 0:
        return "Observing traffic..."

    phase_idx = int(actions[0]) if len(actions) > 0 else 0
    label = PHASE_LABELS.get(phase_idx, f"Phase {phase_idx}")

    changes = sum(1 for a in actions if int(a) % 2 == 0)  # green phases
    total = len(actions)

    return f"{label} ({changes}/{total} TLs green)"


# ── Simulation endpoint (original — Tasks 1.1a, 1.3b) ─
@app.route("/run_simulation", methods=["POST"])
def run_simulation():
    print("[RUN] Simulation triggered")

    success, err_msg = load_model_if_needed()
    if not success:
        print(f"[ERR] {err_msg}")
        return jsonify({"error": err_msg}), 400

    # Task 1.1a: Read density + vehicles from request
    data = request.json or {}
    density = data.get("density", "medium")
    vehicle_count = data.get("vehicles", 150)
    scale = compute_scale(density, vehicle_count)

    print(f"   Density: {density}, Vehicles: {vehicle_count} -> SUMO scale: {scale}")

    # Build per-run config with the requested scale
    run_config = dict(CONFIG)
    run_config["scale"] = scale

    env = None
    try:
        # Task 1.3b: Wrap in try/finally to guarantee env.close()
        env = SumoGymEnv(config=run_config)
        obs, _ = env.reset()

        done = False
        veh_waits = {}
        throughput = 0

        while not done:
            action, _ = model.predict(obs, deterministic=True)
            obs, reward, term, trunc, info = env.step(action)

            done = term or trunc

            try:
                vehicles = env.conn.vehicle.getIDList()
                for v in vehicles:
                    try:
                        w = env.conn.vehicle.getAccumulatedWaitingTime(v)
                        if v not in veh_waits or w > veh_waits[v]:
                            veh_waits[v] = w
                    except:
                        continue
            except:
                pass

            # Safe throughput update
            try:
                throughput += env.conn.simulation.getArrivedNumber()
            except:
                pass

        result = {
            "avg_wait": round(float(np.mean(list(veh_waits.values()))), 1) if veh_waits else 0.0,
            "throughput": int(throughput)
        }

        print("[OK] Simulation done:", result)
        return jsonify(result)

    except Exception as e:
        print(f"[ERR] Simulation error: {e}")
        return jsonify({"error": str(e)}), 500

    finally:
        if env is not None:
            env.close()


# ── SSE Streaming endpoint (Task 2.1a, 2.1b) ─────────
@app.route("/stream_simulation", methods=["GET"])
def stream_simulation():
    """Server-Sent Events endpoint for real-time simulation updates."""

    success, err_msg = load_model_if_needed()
    if not success:
        def error_stream():
            yield f"data: {json.dumps({'error': err_msg})}\n\n"
        return Response(error_stream(), mimetype="text/event-stream")

    density = request.args.get("density", "medium")
    vehicle_count = int(request.args.get("vehicles", 150))
    mode = request.args.get("mode", "single")
    scale = compute_scale(density, vehicle_count)

    print(f"[SSE] Streaming simulation: density={density}, vehicles={vehicle_count} -> SUMO scale: {scale}, mode={mode}")

    run_config = dict(CONFIG)
    run_config["scale"] = scale

    def event_stream():
        env_ppo = None
        env_base = None
        try:
            if mode == "comparison":
                env_ppo = SumoGymEnv(config=run_config, label="ppo")
                env_base = SumoGymEnv(config=run_config, label="baseline")
                
                obs_ppo, _ = env_ppo.reset()
                obs_base, _ = env_base.reset()

                max_steps = run_config["max_steps"]
                delta = run_config["delta_time"]
                done = False
                ppo_throughput = 0
                base_throughput = 0
                step_num = 0
                emit_interval = 2
                veh_waits_ppo = {}
                veh_waits_base = {}

                while not done:
                    # 1. Step PPO
                    action_ppo, _ = model.predict(obs_ppo, deterministic=True)
                    obs_ppo, reward_ppo, term_ppo, trunc_ppo, info_ppo = env_ppo.step(action_ppo)

                    # 2. Step Baseline (random actions)
                    action_base = env_base.action_space.sample()
                    obs_base, reward_base, term_base, trunc_base, info_base = env_base.step(action_base)

                    done = term_ppo or trunc_ppo or term_base or trunc_base
                    step_num += delta

                    # Throughput
                    try:
                        ppo_throughput += env_ppo.conn.simulation.getArrivedNumber()
                    except:
                        pass
                    try:
                        base_throughput += env_base.conn.simulation.getArrivedNumber()
                    except:
                        pass

                    # Track accumulated waiting times across all vehicles
                    try:
                        for v in env_ppo.conn.vehicle.getIDList():
                            w = env_ppo.conn.vehicle.getAccumulatedWaitingTime(v)
                            if v not in veh_waits_ppo or w > veh_waits_ppo[v]:
                                veh_waits_ppo[v] = w
                    except:
                        pass

                    try:
                        for v in env_base.conn.vehicle.getIDList():
                            w = env_base.conn.vehicle.getAccumulatedWaitingTime(v)
                            if v not in veh_waits_base or w > veh_waits_base[v]:
                                veh_waits_base[v] = w
                    except:
                        pass

                    if (step_num // delta) % emit_interval != 0 and not done:
                        continue

                    # Gather live data for PPO
                    try:
                        veh_ppo = env_ppo.conn.vehicle.getIDList()
                        cnt_ppo = len(veh_ppo)
                        wait_ppo = float(np.mean(list(veh_waits_ppo.values()))) if veh_waits_ppo else 0.0

                        tl_ppo = {}
                        for tl in env_ppo.tl_ids:
                            try:
                                tl_ppo[tl] = env_ppo.conn.trafficlight.getPhase(tl)
                            except:
                                pass

                        q_ns_ppo, q_ew_ppo = get_queue_lengths_by_direction(env_ppo.conn)
                        desc_ppo = describe_action(action_ppo, env_ppo.tl_ids)
                        phase_lbl_ppo = PHASE_LABELS.get(list(tl_ppo.values())[0] if tl_ppo else 0, "Unknown")
                    except Exception as e:
                        print(f"PPO metric error: {e}")
                        continue

                    # Gather live data for Baseline
                    try:
                        veh_base = env_base.conn.vehicle.getIDList()
                        cnt_base = len(veh_base)
                        wait_base = float(np.mean(list(veh_waits_base.values()))) if veh_waits_base else 0.0

                        tl_base = {}
                        for tl in env_base.tl_ids:
                            try:
                                tl_base[tl] = env_base.conn.trafficlight.getPhase(tl)
                            except:
                                pass

                        q_ns_base, q_ew_base = get_queue_lengths_by_direction(env_base.conn)
                        desc_base = describe_action(action_base, env_base.tl_ids)
                        phase_lbl_base = PHASE_LABELS.get(list(tl_base.values())[0] if tl_base else 0, "Unknown")
                    except Exception as e:
                        print(f"Baseline metric error: {e}")
                        continue

                    progress = min(int((step_num / max_steps) * 100), 100)

                    event_data = {
                        "step": step_num,
                        "progress": progress,
                        "comparison": True,
                        "ppo": {
                            "tl_phases": tl_ppo,
                            "avg_wait": round(wait_ppo, 1),
                            "throughput": int(ppo_throughput),
                            "queue_ns": q_ns_ppo,
                            "queue_ew": q_ew_ppo,
                            "vehicle_count": cnt_ppo,
                            "action": desc_ppo,
                            "phase_label": phase_lbl_ppo,
                        },
                        "baseline": {
                            "tl_phases": tl_base,
                            "avg_wait": round(wait_base, 1),
                            "throughput": int(base_throughput),
                            "queue_ns": q_ns_base,
                            "queue_ew": q_ew_base,
                            "vehicle_count": cnt_base,
                            "action": desc_base,
                            "phase_label": phase_lbl_base,
                        },
                        "done": done,
                    }
                    yield f"data: {json.dumps(event_data)}\n\n"
                    time.sleep(0.12)

                # Final comparison summary event
                final_data = {
                    "step": step_num,
                    "progress": 100,
                    "comparison": True,
                    "ppo": {
                        "avg_wait": round(float(np.mean(list(veh_waits_ppo.values()))), 1) if veh_waits_ppo else round(wait_ppo, 1),
                        "throughput": int(ppo_throughput),
                    },
                    "baseline": {
                        "avg_wait": round(float(np.mean(list(veh_waits_base.values()))), 1) if veh_waits_base else round(wait_base, 1),
                        "throughput": int(base_throughput),
                    },
                    "done": True,
                    "final": True,
                }
                yield f"data: {json.dumps(final_data)}\n\n"

            else:
                # Single Mode
                env_ppo = SumoGymEnv(config=run_config, label="default")
                obs, _ = env_ppo.reset()

                max_steps = run_config["max_steps"]
                delta = run_config["delta_time"]
                done = False
                total_throughput = 0
                step_num = 0
                avg_wait = 0.0
                emit_interval = 2
                veh_waits_ppo = {}

                while not done:
                    action, _ = model.predict(obs, deterministic=True)
                    obs, reward, term, trunc, info = env_ppo.step(action)
                    done = term or trunc
                    step_num += delta

                    try:
                        total_throughput += env_ppo.conn.simulation.getArrivedNumber()
                    except:
                        pass

                    # Track accumulated waiting times across all vehicles
                    try:
                        for v in env_ppo.conn.vehicle.getIDList():
                            w = env_ppo.conn.vehicle.getAccumulatedWaitingTime(v)
                            if v not in veh_waits_ppo or w > veh_waits_ppo[v]:
                                veh_waits_ppo[v] = w
                    except:
                        pass

                    if (step_num // delta) % emit_interval != 0 and not done:
                        continue

                    try:
                        vehicles = env_ppo.conn.vehicle.getIDList()
                        vehicle_count_live = len(vehicles)

                        avg_wait = float(np.mean(list(veh_waits_ppo.values()))) if veh_waits_ppo else 0.0

                        tl_phases = {}
                        for tl in env_ppo.tl_ids:
                            try:
                                tl_phases[tl] = env_ppo.conn.trafficlight.getPhase(tl)
                            except:
                                pass

                        queue_ns, queue_ew = get_queue_lengths_by_direction(env_ppo.conn)
                        progress = min(int((step_num / max_steps) * 100), 100)
                        action_desc = describe_action(action, env_ppo.tl_ids)

                        if tl_phases:
                            dominant_phase = list(tl_phases.values())[0]
                            phase_label = PHASE_LABELS.get(dominant_phase, f"Phase {dominant_phase}")
                        else:
                            phase_label = "Unknown"

                        event_data = {
                            "step": step_num,
                            "progress": progress,
                            "comparison": False,
                            "tl_phases": tl_phases,
                            "avg_wait": round(avg_wait, 1),
                            "throughput": int(total_throughput),
                            "queue_ns": queue_ns,
                            "queue_ew": queue_ew,
                            "vehicle_count": vehicle_count_live,
                            "action": action_desc,
                            "phase_label": phase_label,
                            "done": done,
                        }
                        yield f"data: {json.dumps(event_data)}\n\n"
                        time.sleep(0.12)

                    except Exception as e:
                        print(f"[SSE] Error gathering data: {e}")
                        continue

                # Final single summary event
                final_avg_wait = round(float(np.mean(list(veh_waits_ppo.values()))), 1) if veh_waits_ppo else round(avg_wait, 1)
                final_data = {
                    "step": step_num,
                    "progress": 100,
                    "comparison": False,
                    "avg_wait": final_avg_wait,
                    "throughput": int(total_throughput),
                    "done": True,
                    "final": True,
                }
                yield f"data: {json.dumps(final_data)}\n\n"

        except Exception as e:
            print(f"[SSE] Simulation error: {e}")
            yield f"data: {json.dumps({'error': str(e), 'done': True})}\n\n"

        finally:
            if env_ppo is not None:
                env_ppo.close()
            if env_base is not None:
                env_base.close()
            print("[SSE] Stream closed.")

    return Response(
        event_stream(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        }
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)