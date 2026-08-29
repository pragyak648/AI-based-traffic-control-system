import os
import sys
import numpy as np
import gymnasium as gym
from gymnasium import spaces

# Ensure SUMO_HOME is set and tools are imported
if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    sys.exit("Please declare environment variable 'SUMO_HOME'")

import traci

class SumoTrafficEnv(gym.Env):
    """
    Custom Gymnasium environment wrapping a single SUMO intersection (Node A0).
    Observation space is 17-dimensional:
      - [0-7]: Queue lengths (halting vehicles) normalized by 30 on the 8 incoming lanes.
      - [8-15]: Total waiting time normalized by 300s on the 8 incoming lanes.
      - [16]: Current active phase (0 to 3) normalized by 3.0.
    Action space:
      - 0: NS Straight
      - 1: NS Left
      - 2: EW Straight
      - 3: EW Left
    """
    metadata = {"render_modes": ["human"]}

    def __init__(self, sumo_cfg="mini_traffic.sumocfg", max_steps=3600, delta_time=5, yellow_time=3, use_gui=False):
        super().__init__()
        self.sumo_cfg = sumo_cfg
        self.max_steps = max_steps
        self.delta_time = delta_time
        self.yellow_time = yellow_time
        self.use_gui = use_gui
        
        # SUMO binary choice
        sumo_bin = "sumo-gui.exe" if self.use_gui else "sumo.exe"
        self.sumo_binary = os.path.join(os.environ['SUMO_HOME'], 'bin', sumo_bin)
        self.sumo_cmd = [self.sumo_binary, "-c", self.sumo_cfg]
        
        # State variables
        self.tls_id = "A0"
        self.lanes = [
            'bottom0A0_0', 'bottom0A0_1',
            'left0A0_0', 'left0A0_1',
            'right0A0_0', 'right0A0_1',
            'top0A0_0', 'top0A0_1'
        ]
        
        # Green states for the 4 actions
        self.green_states = {
            0: "GGGrrrrrrrGGGrrrrrrr",  # NS Straight Green
            1: "rrrGGrrrrrrrrGGrrrrr",  # NS Left Green
            2: "rrrrrGGGrrrrrrrGGGrr",  # EW Straight Green
            3: "rrrrrrrrGGrrrrrrrrGG"   # EW Left Green
        }
        
        # Action space: 4 discrete phases
        self.action_space = spaces.Discrete(4)
        
        # Observation space: 17 elements
        self.observation_space = spaces.Box(low=0.0, high=1.0, shape=(17,), dtype=np.float32)
        
        self.traci_started = False
        self.sim_step = 0
        self.current_action = 0
        
        # Evaluation Metrics Tracking
        self.seen_vehicles = set()
        self.total_waiting_time = 0.0
        self.total_queue = 0.0

    def _get_obs(self):
        queues = []
        waits = []
        for lane in self.lanes:
            q = traci.lane.getLastStepHaltingNumber(lane)
            w = traci.lane.getWaitingTime(lane)
            queues.append(np.clip(q / 30.0, 0.0, 1.0))
            waits.append(np.clip(w / 300.0, 0.0, 1.0))
        
        phase = self.current_action / 3.0
        obs = np.array(queues + waits + [phase], dtype=np.float32)
        return obs

    def _get_info(self):
        active_vehs = len(traci.vehicle.getIDList())
        total_vehs = len(self.seen_vehicles)
        
        return {
            "step": self.sim_step,
            "current_action": self.current_action,
            "total_waiting_time": self.total_waiting_time,
            "total_queue": self.total_queue,
            "seen_vehicles_count": total_vehs,
            "throughput": total_vehs - active_vehs
        }

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        
        if self.traci_started:
            try:
                traci.close()
            except Exception:
                pass
            self.traci_started = False
        
        # Start SUMO
        traci.start(self.sumo_cmd)
        self.traci_started = True
        self.sim_step = 0
        self.current_action = 0
        
        # Reset Metrics
        self.seen_vehicles = set()
        self.total_waiting_time = 0.0
        self.total_queue = 0.0
        
        # Set initial traffic light state
        traci.trafficlight.setRedYellowGreenState(self.tls_id, self.green_states[self.current_action])
        traci.simulationStep()
        self.sim_step += 1
        
        # Update metrics for the initial step
        self._update_metrics()
        
        obs = self._get_obs()
        info = self._get_info()
        return obs, info

    def _update_metrics(self):
        active_vehs = traci.vehicle.getIDList()
        self.seen_vehicles.update(active_vehs)
        for lane in self.lanes:
            self.total_waiting_time += traci.lane.getWaitingTime(lane)
            self.total_queue += traci.lane.getLastStepHaltingNumber(lane)



    def step(self, action):
        action = int(action)
        prev_total_wait = self.total_waiting_time
        
        # Transition logic with yellow phase
        if action != self.current_action:
            # Generate yellow state
            current_state = self.green_states[self.current_action]
            next_state = self.green_states[action]
            yellow_state = list(current_state)
            for i in range(len(yellow_state)):
                if yellow_state[i] in ['G', 'g'] and next_state[i] == 'r':
                    yellow_state[i] = 'y'
            yellow_state_str = "".join(yellow_state)
            
            # Step yellow
            traci.trafficlight.setRedYellowGreenState(self.tls_id, yellow_state_str)
            for _ in range(self.yellow_time):
                traci.simulationStep()
                self.sim_step += 1
                self._update_metrics()
            
            # Step green
            traci.trafficlight.setRedYellowGreenState(self.tls_id, next_state)
            for _ in range(self.delta_time - self.yellow_time):
                traci.simulationStep()
                self.sim_step += 1
                self._update_metrics()
                
            self.current_action = action
        else:
            # Step green for the entire control step
            traci.trafficlight.setRedYellowGreenState(self.tls_id, self.green_states[action])
            for _ in range(self.delta_time):
                traci.simulationStep()
                self.sim_step += 1
                self._update_metrics()
        
        # Reward is the negative of waiting time accumulated during this control step
        reward = float(-(self.total_waiting_time - prev_total_wait))
        
        terminated = traci.simulation.getMinExpectedNumber() == 0
        truncated = self.sim_step >= self.max_steps
        
        obs = self._get_obs()
        info = self._get_info()
        
        return obs, reward, terminated, truncated, info

    def close(self):
        if self.traci_started:
            try:
                traci.close()
            except Exception:
                pass
            self.traci_started = False
