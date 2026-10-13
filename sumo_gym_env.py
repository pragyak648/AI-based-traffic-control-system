import os
import sys
from collections import deque
import numpy as np
import gymnasium as gym
from gymnasium import spaces

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ─────────────────────────────────────────────────────────
# SUMO SETUP
# ─────────────────────────────────────────────────────────
def setup_sumo_env():
    if "SUMO_HOME" in os.environ:
        return os.environ["SUMO_HOME"]
    
    candidates = [
        r"C:\Program Files (x86)\Eclipse\Sumo",
        r"C:\Program Files\Eclipse\Sumo",
        r"C:\Sumo",
        r"C:\sumo"
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            os.environ["SUMO_HOME"] = candidate
            return candidate
    return None

SUMO_HOME = setup_sumo_env()
if SUMO_HOME:
    tools_dir = os.path.join(SUMO_HOME, 'tools')
    if tools_dir not in sys.path:
        sys.path.append(tools_dir)

import traci

# ─────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────
CONFIG = {
    "sumo_cfg":    os.path.join(BASE_DIR, "simulation.sumocfg"),
    "max_steps":   900,
    "delta_time":  5,
    "yellow_time": 3,
    "min_green":   10,
    "use_gui":     False,
    "frame_stack": 4,
    "scale":       1.0,
}

# NORMALIZATION
MAX_QUEUE = 15.0
MAX_WAIT  = 80.6
MAX_SPEED = 10.42
OBS_PER_TL = 8

# FIXED TL COUNT
NUM_TLS = 6

# TARGET TLs
RL_CONTROLLED_TLS = [
    "3105878994", 
    "3105878995", 
    "3105878996", 
    "3644594046", 
    "3644594049", 
    "3644594051"
]

# ─────────────────────────────────────────────────────────
# ENVIRONMENT
# ─────────────────────────────────────────────────────────
class SumoGymEnv(gym.Env):

    def __init__(self, config=CONFIG, label="default"):
        super().__init__()
        self.cfg = config
        self.label = label
        self.step_count = 0
        self.episode = 0

        self.tl_ids = []
        self.phase_counts = []
        self.green_timer = {}
        self.tl_neighbour = {}
        self.frame_stack = {}

        # Fixed observation size
        self.total_obs_dim = OBS_PER_TL * self.cfg["frame_stack"] * NUM_TLS

        self.action_space = spaces.MultiDiscrete([4] * NUM_TLS)

        self.observation_space = spaces.Box(
            low=0.0,
            high=1.0,
            shape=(self.total_obs_dim,),
            dtype=np.float32
        )

    # ─────────────────────────────────────────────────────────
    # RESET
    # ─────────────────────────────────────────────────────────
    def reset(self, seed=None, options=None):
        super().reset(seed=seed)

        # 🔥 FIX: ensure clean TraCI connection
        try:
            if traci.isLoaded(self.label):
                traci.getConnection(self.label).close()
        except:
            pass

        self.step_count = 0
        self.episode += 1
        self.green_timer = {}
        self.frame_stack = {}

        scale = self.cfg.get("scale", 1.0)
        traci.start([
            "sumo",
            "-c", self.cfg["sumo_cfg"],
            "--scale", str(scale),
            "--no-step-log", "true",
            "--no-warnings", "true"
        ], label=self.label)

        self.conn = traci.getConnection(self.label)

        all_tls = list(self.conn.trafficlight.getIDList())
        print("Total TLs in map:", len(all_tls))
        print("TL IDs:", all_tls)
        self.tl_ids = [tl for tl in RL_CONTROLLED_TLS if tl in all_tls]
        print("Controlled TLs:", self.tl_ids)
        print("Count:", len(self.tl_ids))

        if len(self.tl_ids) < NUM_TLS:
            self.tl_ids = all_tls[:NUM_TLS]

        # Phase counts
        self.phase_counts = []
        for tl in self.tl_ids:
            phases = self.conn.trafficlight.getCompleteRedYellowGreenDefinition(tl)[0].phases
            self.phase_counts.append(len(phases))

        # Neighbours
        for i, tl in enumerate(self.tl_ids):
            self.tl_neighbour[tl] = (
                self.tl_ids[(i - 1) % NUM_TLS],
                self.tl_ids[(i + 1) % NUM_TLS]
            )

        self.action_space = spaces.MultiDiscrete(self.phase_counts)

        for tl in self.tl_ids:
            self.green_timer[tl] = 0
            self.frame_stack[tl] = deque(
                [np.zeros(OBS_PER_TL, dtype=np.float32)] * self.cfg["frame_stack"],
                maxlen=self.cfg["frame_stack"]
            )

        return self._get_obs(), {}

    # ─────────────────────────────────────────────────────────
    # STEP
    # ─────────────────────────────────────────────────────────
    def step(self, actions):
        self._apply_action(actions)

        for _ in range(self.cfg["delta_time"]):
            self.conn.simulationStep()

        self.step_count += self.cfg["delta_time"]

        obs = self._get_obs()
        rewards = self._compute_local_rewards()
        reward = float(np.mean(rewards))

        done = (
            self.conn.simulation.getMinExpectedNumber() == 0
            or self.step_count >= self.cfg["max_steps"]
        )

        info = {
            "step": self.step_count,
            "vehicle_count": len(self.conn.vehicle.getIDList())
        }

        return obs, reward, done, False, info

    # ─────────────────────────────────────────────────────────
    # OBSERVATION
    # ─────────────────────────────────────────────────────────
    def _get_single_tl_obs(self, tl):
        lanes = list(set(self.conn.trafficlight.getControlledLanes(tl)))

        queue = np.mean([self.conn.lane.getLastStepHaltingNumber(l) for l in lanes])
        wait  = np.mean([self.conn.lane.getWaitingTime(l) for l in lanes])
        speed = np.mean([self.conn.lane.getLastStepMeanSpeed(l) for l in lanes])

        phase = self.conn.trafficlight.getPhase(tl)
        num_p = self.phase_counts[self.tl_ids.index(tl)]

        return np.array([
            min(queue / MAX_QUEUE, 1.0),
            min(wait  / MAX_WAIT,  1.0),
            min(speed / MAX_SPEED, 1.0),
            phase / max(num_p, 1)
        ], dtype=np.float32)

    def _get_obs(self):
        obs_all = []

        for tl in self.tl_ids:
            own = self._get_single_tl_obs(tl)

            left, right = self.tl_neighbour[tl]
            l_obs = self._get_single_tl_obs(left)
            r_obs = self._get_single_tl_obs(right)

            frame = np.concatenate([
                own,
                [l_obs[0], l_obs[3]],
                [r_obs[0], r_obs[3]]
            ])

            self.frame_stack[tl].append(frame)
            stacked = np.concatenate(list(self.frame_stack[tl]))
            obs_all.append(stacked)

        obs = np.concatenate(obs_all)

        if len(obs) < self.total_obs_dim:
            obs = np.pad(obs, (0, self.total_obs_dim - len(obs)))

        return obs.astype(np.float32)

    # ─────────────────────────────────────────────────────────
    # REWARD
    # ─────────────────────────────────────────────────────────
    def _compute_local_rewards(self):
        rewards = []

        for tl in self.tl_ids:
            lanes = list(set(self.conn.trafficlight.getControlledLanes(tl)))

            waits = []
            speeds = []

            for lane in lanes:
                veh_ids = self.conn.lane.getLastStepVehicleIDs(lane)

                for v in veh_ids:
                    try:
                        if self.conn.vehicle.exists(v):
                            waits.append(self.conn.vehicle.getWaitingTime(v))
                            speeds.append(self.conn.vehicle.getSpeed(v))
                    except:
                        continue

            avg_wait = np.mean(waits) if len(waits) > 0 else 0.0
            avg_speed = np.mean(speeds) if len(speeds) > 0 else MAX_SPEED

            wait_penalty = -(avg_wait / MAX_WAIT) * 3.0
            speed_bonus  = (avg_speed / MAX_SPEED) * 1.0

            rewards.append(wait_penalty + speed_bonus)

        return rewards

    # ─────────────────────────────────────────────────────────
    # ACTION
    # ─────────────────────────────────────────────────────────
    def _apply_action(self, actions):
        min_green = self.cfg.get("min_green", 10)
        for i, tl in enumerate(self.tl_ids):
            action = int(actions[i])
            cur_phase = self.conn.trafficlight.getPhase(tl)
            new_phase = action % self.phase_counts[i]

            # Require minimum time of 10s before switching phases
            if new_phase != cur_phase:
                if self.green_timer[tl] >= min_green:
                    self.conn.trafficlight.setPhase(tl, new_phase)
                    self.green_timer[tl] = 0
                else:
                    # Actively hold the current phase so SUMO internal timer does not switch prematurely
                    self.conn.trafficlight.setPhase(tl, cur_phase)
                    self.green_timer[tl] += self.cfg["delta_time"]
            else:
                self.conn.trafficlight.setPhase(tl, cur_phase)
                self.green_timer[tl] += self.cfg["delta_time"]

    # ─────────────────────────────────────────────────────────
    # CLOSE
    # ─────────────────────────────────────────────────────────
    def close(self):
        try:
            self.conn.close()
        except:
            pass

if __name__ == "__main__":
    env = SumoGymEnv()

    print("Starting environment...")

    obs, _ = env.reset()   # 🔥 THIS triggers your prints

    print("Observation shape:", obs.shape)

    env.close()