"""
traci_connection.py
-------------------
Phase 2: TraCI Connection — Live SUMO ↔ Python Bridge

⚠️  DEPRECATED: This module is kept for reference only.
    Use `sumo_gym_env.py` (SumoGymEnv) for all RL training and
    dashboard simulation. SumoGymEnv provides a Gymnasium-compatible
    API with labeled TraCI connections and frame-stacked observations.

This script:
1. Connects Python to a running SUMO simulation via TraCI
2. Reads real-time traffic state (speeds, queues, waiting times)
3. Controls traffic light phases
4. Resets simulation for RL training episodes

REQUIREMENTS:
    - SUMO installed (https://sumo.dlr.de)
    - pip install traci sumolib

USAGE:
    python traci_connection.py

FILES NEEDED (relative to project root):
    - MANITmap_with_tls.net.xml  (network file with traffic lights)
    - routes.xml                 (vehicle routes)
    - simulation.sumocfg         (SUMO config)
"""

import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SUMO_CFG = os.path.join(BASE_DIR, "simulation.sumocfg")


# ──────────────────────────────────────────────────────────
# STEP 1: FIND SUMO AND SETUP TRACI
# ──────────────────────────────────────────────────────────

# Common SUMO installation paths on Windows
SUMO_PATHS = [
    r"C:\Program Files (x86)\Eclipse\Sumo",
    r"C:\Program Files\Eclipse\Sumo",
    r"C:\Sumo",
    r"C:\sumo",
]

def find_sumo():
    """Auto-detect SUMO installation path."""
    # Check environment variable first
    if "SUMO_HOME" in os.environ:
        return os.environ["SUMO_HOME"]

    for path in SUMO_PATHS:
        if os.path.exists(path):
            return path

    return None

def setup_traci():
    """Configure TraCI and import it."""
    sumo_home = find_sumo()

    if sumo_home is None:
        print("[ERROR] SUMO not found!")
        print("  Please set SUMO_HOME environment variable, e.g.:")
        print(r"  set SUMO_HOME=C:\Program Files (x86)\Eclipse\Sumo")
        sys.exit(1)

    print(f"[INFO] SUMO found at: {sumo_home}")
    os.environ["SUMO_HOME"] = sumo_home

    # Add TraCI to Python path
    traci_path = os.path.join(sumo_home, "tools")
    if traci_path not in sys.path:
        sys.path.append(traci_path)

    try:
        import traci
        import sumolib
        print("[OK] TraCI imported successfully")
        return traci, sumolib
    except ImportError:
        print("[ERROR] Could not import TraCI.")
        print("  Try: python -m pip install traci sumolib")
        sys.exit(1)


# ──────────────────────────────────────────────────────────
# STEP 2: SUMO ENVIRONMENT CLASS
# ──────────────────────────────────────────────────────────

class SumoEnvironment:
    """
    Wraps SUMO simulation for RL training.

    Key methods:
        reset()  → start new episode, return initial state
        step()   → apply action, advance sim, return (state, reward, done)
        close()  → shut down SUMO
    """

    def __init__(self,
                 config_file=None,
                 max_steps=3600,
                 use_gui=False):

        self.config_file = config_file if config_file is not None else DEFAULT_SUMO_CFG
        self.max_steps   = max_steps
        self.use_gui     = use_gui
        self.step_count  = 0
        self.traci       = None

        # Setup TraCI
        traci, sumolib = setup_traci()
        self.traci   = traci
        self.sumolib = sumolib

        print(f"[INFO] SumoEnvironment initialized")
        print(f"  Config   : {self.config_file}")
        print(f"  Max steps: {max_steps}")
        print(f"  GUI      : {use_gui}")


    # ── Start / Reset ──────────────────────────────────────
    def reset(self):
        """Start or restart the simulation. Returns initial state."""

        # Close existing connection if running
        try:
            self.traci.close()
        except Exception:
            pass

        # Choose sumo or sumo-gui
        sumo_binary = "sumo-gui" if self.use_gui else "sumo"

        sumo_cmd = [
            sumo_binary,
            "-c", self.config_file,
            "--no-step-log", "true",       # suppress step logs
            "--waiting-time-memory", "1000",
            "--time-to-teleport", "-1",     # disable teleporting
        ]

        self.traci.start(sumo_cmd)
        self.step_count = 0

        # Get traffic light IDs
        self.tl_ids = self.traci.trafficlight.getIDList()
        print(f"[INFO] Simulation started | Traffic lights found: {list(self.tl_ids)}")

        return self._get_state()


    # ── Step ───────────────────────────────────────────────
    def step(self, action):
        """
        Apply action and advance simulation by 1 step.

        action: index of traffic light phase to set
                (applied to the first traffic light for now)

        Returns:
            state  : current observation
            reward : reward signal
            done   : True if episode ended
        """
        # Apply action to traffic light
        self._apply_action(action)

        # Advance simulation
        self.traci.simulationStep()
        self.step_count += 1

        # Get new state, reward, done
        state  = self._get_state()
        reward = self._get_reward()
        done   = self._is_done()

        return state, reward, done


    # ── State ──────────────────────────────────────────────
    def _get_state(self):
        """
        Observe current traffic state.

        Returns a dict with:
            - avg_speed       : mean vehicle speed (m/s)
            - total_waiting   : total waiting time across all vehicles
            - vehicle_count   : number of vehicles in simulation
            - avg_queue       : average queue length per traffic light
            - tl_phases       : current phase of each traffic light
        """
        vehicles = self.traci.vehicle.getIDList()

        if len(vehicles) == 0:
            return {
                "avg_speed":     0.0,
                "total_waiting": 0.0,
                "vehicle_count": 0,
                "avg_queue":     0.0,
                "tl_phases":     self._get_tl_phases(),
                "step":          self.step_count,
            }

        # Vehicle metrics
        speeds  = [self.traci.vehicle.getSpeed(v) for v in vehicles]
        waiting = [self.traci.vehicle.getWaitingTime(v) for v in vehicles]

        # Queue length per traffic light lane
        queues = []
        for tl_id in self.tl_ids:
            lanes = self.traci.trafficlight.getControlledLanes(tl_id)
            for lane in set(lanes):  # unique lanes
                queues.append(self.traci.lane.getLastStepHaltingNumber(lane))

        state = {
            "avg_speed":     sum(speeds) / len(speeds),
            "total_waiting": sum(waiting),
            "vehicle_count": len(vehicles),
            "avg_queue":     sum(queues) / max(len(queues), 1),
            "tl_phases":     self._get_tl_phases(),
            "step":          self.step_count,
        }

        return state


    # ── Reward ─────────────────────────────────────────────
    def _get_reward(self):
        """
        Reward function combining all 3 optimization goals:
            - Minimize waiting time   (most important)
            - Minimize time loss
            - Maximize speed

        reward = -(α * waiting + β * queue) + γ * speed
        """
        vehicles = self.traci.vehicle.getIDList()

        if len(vehicles) == 0:
            return 0.0

        waiting = [self.traci.vehicle.getWaitingTime(v) for v in vehicles]
        speeds  = [self.traci.vehicle.getSpeed(v) for v in vehicles]

        avg_waiting = sum(waiting) / len(waiting)
        avg_speed   = sum(speeds)  / len(speeds)

        # Queue penalty
        queues = []
        for tl_id in self.tl_ids:
            lanes = self.traci.trafficlight.getControlledLanes(tl_id)
            for lane in set(lanes):
                queues.append(self.traci.lane.getLastStepHaltingNumber(lane))
        avg_queue = sum(queues) / max(len(queues), 1)

        # Reward formula (tune α, β, γ to adjust priorities)
        alpha = 0.5   # waiting time weight
        beta  = 0.3   # queue length weight
        gamma = 0.2   # speed bonus weight

        reward = (
            - alpha * avg_waiting
            - beta  * avg_queue
            + gamma * avg_speed
        )

        return round(reward, 4)


    # ── Action ─────────────────────────────────────────────
    def _apply_action(self, action):
        """
        Set traffic light phase.
        action = integer index of the phase to activate.
        Applied to all traffic lights (can be refined later per-intersection).
        """
        if len(self.tl_ids) == 0:
            return

        for tl_id in self.tl_ids:
            num_phases = len(self.traci.trafficlight.getCompleteRedYellowGreenDefinition(tl_id)[0].phases)
            phase = action % num_phases   # wrap around if action > num_phases
            self.traci.trafficlight.setPhase(tl_id, phase)


    # ── Traffic Light Phases ───────────────────────────────
    def _get_tl_phases(self):
        """Get current phase index for each traffic light."""
        return {tl: self.traci.trafficlight.getPhase(tl) for tl in self.tl_ids}


    # ── Done ───────────────────────────────────────────────
    def _is_done(self):
        """Episode ends when max steps reached or no vehicles left."""
        if self.step_count >= self.max_steps:
            return True
        if self.traci.simulation.getMinExpectedNumber() == 0:
            return True
        return False


    # ── Close ──────────────────────────────────────────────
    def close(self):
        """Shut down SUMO."""
        try:
            self.traci.close()
            print("[INFO] SUMO simulation closed.")
        except Exception:
            pass


# ──────────────────────────────────────────────────────────
# STEP 3: TEST THE CONNECTION
# ──────────────────────────────────────────────────────────

def test_connection():
    """
    Run a quick test: connect to SUMO, run 10 steps, print state.
    This verifies everything works before building the RL agent.
    """
    print("\n" + "="*55)
    print("  TRACI CONNECTION TEST")
    print("="*55)

    env = SumoEnvironment(
        config_file=DEFAULT_SUMO_CFG,
        max_steps=100,
        use_gui=False   # set True to watch the simulation
    )

    # Reset — starts SUMO
    print("\n[TEST] Resetting environment...")
    state = env.reset()
    print(f"[TEST] Initial state: {state}")

    # Run 10 steps with random actions
    print("\n[TEST] Running 10 steps...")
    for i in range(10):
        action = i % 4          # cycle through phases 0,1,2,3
        state, reward, done = env.step(action)

        print(f"  Step {i+1:2d} | "
              f"Vehicles: {state['vehicle_count']:4d} | "
              f"Avg speed: {state['avg_speed']:5.2f} m/s | "
              f"Waiting: {state['total_waiting']:8.1f} s | "
              f"Reward: {reward:7.3f}")

        if done:
            print("[TEST] Episode finished early.")
            break

    env.close()
    print("\n[✓] TraCI connection test PASSED — ready for RL training!")


# ──────────────────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    test_connection()
