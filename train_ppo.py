"""
train_ppo.py (FINAL — FIXED for 192-dim env)
-------------------------------------------
✔ DummyVecEnv added (fixes shape mismatch)
✔ Works with frame stacking + multi-TL env
✔ Stable-Baselines3 compatible
"""

import os
import numpy as np
from datetime import datetime

from stable_baselines3 import PPO
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.vec_env import DummyVecEnv

from sumo_gym_env import SumoGymEnv


BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CFG = {
    "total_timesteps": 150000,
    "learning_rate":   1e-3,
    "n_steps":         512,
    "batch_size":      64,
    "n_epochs":        5,
    "gamma":           0.95,
    "clip_range":      0.2,
    "ent_coef":        0.05,
    "model_dir":       os.path.join(BASE_DIR, "models"),
    "log_dir":         os.path.join(BASE_DIR, "logs"),
}


# ─────────────────────────────────────────────────────────
# CALLBACK
# ─────────────────────────────────────────────────────────
class ProgressCallback(BaseCallback):

    def __init__(self, total_steps, print_freq=1000):
        super().__init__()
        self.total_steps = total_steps
        self.print_freq  = print_freq
        self.start_time  = None
        self.best_reward = -np.inf

    def _on_training_start(self):
        self.start_time = datetime.now()
        print("\n" + "="*60)
        print("  PPO TRAINING STARTED")
        print(f"  Total timesteps : {self.total_steps:,}")
        print("="*60)

    def _on_step(self):
        if self.num_timesteps % self.print_freq == 0:
            pct = self.num_timesteps / self.total_steps * 100
            elapsed = (datetime.now() - self.start_time).seconds

            if len(self.model.ep_info_buffer) > 0:
                rewards = [ep["r"] for ep in self.model.ep_info_buffer]
                avg_r = np.mean(rewards)

                if avg_r > self.best_reward:
                    self.best_reward = avg_r

                print(f"[{pct:5.1f}%] Step {self.num_timesteps:7,} | "
                      f"Reward: {avg_r:7.2f} | Best: {self.best_reward:7.2f}")
        return True

    def _on_training_end(self):
        elapsed = (datetime.now() - self.start_time).seconds
        print("\n" + "="*60)
        print("  TRAINING COMPLETE")
        print(f"  Time: {elapsed//60}m {elapsed%60}s")
        print(f"  Best reward: {self.best_reward:.2f}")
        print("="*60)


# ─────────────────────────────────────────────────────────
# TRAIN
# ─────────────────────────────────────────────────────────
def train():

    os.makedirs(CFG["model_dir"], exist_ok=True)
    os.makedirs(CFG["log_dir"], exist_ok=True)

    print("[INFO] Creating environment...")

    # ✅ FIX: Wrap with DummyVecEnv
    env = DummyVecEnv([
        lambda: Monitor(
            SumoGymEnv(),
            os.path.join(CFG["log_dir"], "monitor")
        )
    ])

    # Debug shape
    obs = env.reset()
    print("Observation shape:", obs.shape)   # should be (1, 192)

    print("[INFO] Building PPO model...")

    model = PPO(
        policy="MlpPolicy",
        env=env,
        learning_rate=CFG["learning_rate"],
        n_steps=CFG["n_steps"],
        batch_size=CFG["batch_size"],
        n_epochs=CFG["n_epochs"],
        gamma=CFG["gamma"],
        clip_range=CFG["clip_range"],
        ent_coef=CFG["ent_coef"],
        tensorboard_log=CFG["log_dir"],
        verbose=1,
    )

    total_params = sum(p.numel() for p in model.policy.parameters())
    print(f"\nNeural Network: {env.observation_space.shape} → [64,64]")
    print(f"Total params: {total_params:,}\n")

    callback = ProgressCallback(CFG["total_timesteps"])

    model.learn(
        total_timesteps=CFG["total_timesteps"],
        callback=callback,
        tb_log_name="ppo_sumo_v5",
        reset_num_timesteps=True,
    )

    # Save model
    path = os.path.join(CFG["model_dir"], "ppo_sumo_v5_final")
    model.save(path)

    print(f"\n[✓] Model saved: {path}.zip")

    env.close()


# ─────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    train()