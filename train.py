import os
import sys
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import CheckpointCallback

# Import our custom environment
from env import SumoTrafficEnv

def train_agent():
    print("Initializing SumoTrafficEnv for training...")
    # 3600 seconds per episode, 5 seconds per control step = 720 steps per episode.
    env = SumoTrafficEnv(max_steps=3600, delta_time=5, yellow_time=3, use_gui=False)

    print("Configuring PPO model...")
    policy_kwargs = dict(net_arch=dict(pi=[64, 64], vf=[64, 64]))
    model = PPO(
        "MlpPolicy",
        env,
        verbose=1,
        learning_rate=3e-4,
        n_steps=2048,
        batch_size=64,
        n_epochs=10,
        gamma=0.99,
        gae_lambda=0.95,
        clip_range=0.2,
        ent_coef=0.01,
        policy_kwargs=policy_kwargs,
        tensorboard_log="./tensorboard_logs/"
    )

    print("Starting training for 50,000 timesteps...")
    checkpoint_callback = CheckpointCallback(
        save_freq=10000,
        save_path="./checkpoints/",
        name_prefix="ppo_traffic"
    )

    model.learn(total_timesteps=15000, callback=checkpoint_callback)
    
    print("Training complete! Saving final model...")
    model.save("ppo_traffic_light")
    
    # Close the environment
    env.close()
    print("Environment closed and model saved successfully.")

if __name__ == "__main__":
    train_agent()
