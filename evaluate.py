import os
import sys
import json
import numpy as np
import matplotlib.pyplot as plt
from stable_baselines3 import PPO

# Import our custom environment
from env import SumoTrafficEnv

def run_ppo_evaluation(sumo_cfg, num_trials=10, max_steps=3600):
    print(f"Loading trained PPO model 'ppo_traffic_light'...")
    model = PPO.load("ppo_traffic_light")
    
    # 3600 seconds max, 5 seconds per control step = 720 steps max.
    env = SumoTrafficEnv(sumo_cfg=sumo_cfg, max_steps=max_steps, use_gui=False)
    
    results = []
    
    print(f"Running {num_trials} evaluation trials using the PPO agent...")
    for trial in range(1, num_trials + 1):
        print(f"Executing Trial {trial}/{num_trials}...")
        obs, info = env.reset()
        terminated = False
        truncated = False
        
        while not (terminated or truncated):
            action, _ = model.predict(obs, deterministic=True)
            obs, reward, terminated, truncated, info = env.step(action)
            
        # Extract metrics from info dict at the end of the episode
        total_waiting_time = info["total_waiting_time"]
        seen_vehicles = info["seen_vehicles_count"]
        throughput = info["throughput"]
        total_queue = info["total_queue"]
        steps = info["step"]
        
        avg_wait = total_waiting_time / seen_vehicles if seen_vehicles > 0 else 0.0
        avg_queue = total_queue / (steps * len(env.lanes)) if steps > 0 else 0.0
        
        metrics = {
            "avg_wait": avg_wait,
            "throughput": throughput,
            "avg_queue": avg_queue,
            "total_vehs": seen_vehicles
        }
        results.append(metrics)
        print(f"  Trial {trial} Results: Avg Wait = {metrics['avg_wait']:.2f}s, Throughput = {metrics['throughput']}, Avg Queue = {metrics['avg_queue']:.2f}")
        
    env.close()
    
    avg_waits = [r["avg_wait"] for r in results]
    throughputs = [r["throughput"] for r in results]
    avg_queues = [r["avg_queue"] for r in results]
    
    summary = {
        "trials": results,
        "mean_avg_wait": float(np.mean(avg_waits)),
        "mean_throughput": float(np.mean(throughputs)),
        "mean_avg_queue": float(np.mean(avg_queues))
    }
    return summary

def generate_comparison_plots(baseline, ppo):
    # Data preparation
    categories = ['Average Wait (s)', 'Throughput (veh)', 'Avg Queue/Lane']
    
    baseline_vals = [baseline['mean_avg_wait'], baseline['mean_throughput'], baseline['mean_avg_queue']]
    ppo_vals = [ppo['mean_avg_wait'], ppo['mean_throughput'], ppo['mean_avg_queue']]
    
    x = np.arange(len(categories))
    width = 0.35
    
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    # 1. Average Wait Plot
    axes[0].bar('Baseline', baseline['mean_avg_wait'], width, label='Baseline', color='#E24A33')
    axes[0].bar('PPO Agent', ppo['mean_avg_wait'], width, label='PPO Agent', color='#348ABD')
    axes[0].set_ylabel('Seconds')
    axes[0].set_title('Mean Average Wait Time per Vehicle')
    axes[0].grid(axis='y', linestyle='--', alpha=0.7)
    
    # 2. Throughput Plot
    axes[1].bar('Baseline', baseline['mean_throughput'], width, label='Baseline', color='#E24A33')
    axes[1].bar('PPO Agent', ppo['mean_throughput'], width, label='PPO Agent', color='#348ABD')
    axes[1].set_ylabel('Vehicles Completed')
    axes[1].set_title('Mean System Throughput')
    axes[1].grid(axis='y', linestyle='--', alpha=0.7)
    
    # 3. Average Queue Plot
    axes[2].bar('Baseline', baseline['mean_avg_queue'], width, label='Baseline', color='#E24A33')
    axes[2].bar('PPO Agent', ppo['mean_avg_queue'], width, label='PPO Agent', color='#348ABD')
    axes[2].set_ylabel('Vehicles per Lane')
    axes[2].set_title('Mean Average Queue Length')
    axes[2].grid(axis='y', linestyle='--', alpha=0.7)
    
    plt.suptitle('Performance Comparison: Fixed-Time Baseline vs. PPO Agent', fontsize=16, fontweight='bold', y=1.02)
    plt.tight_layout()
    
    plot_path = "evaluation_comparison.png"
    plt.savefig(plot_path, dpi=300, bbox_inches='tight')
    print(f"Comparison plot saved successfully to {plot_path}.")
    plt.close()

def main():
    sumo_cfg = "mini_traffic.sumocfg"
    
    # Load baseline results
    if not os.path.exists("baseline_results.json"):
        print("Error: baseline_results.json not found! Please run baseline.py first.")
        sys.exit(1)
        
    with open("baseline_results.json", "r") as f:
        baseline_summary = json.load(f)
        
    # Run evaluation
    ppo_summary = run_ppo_evaluation(sumo_cfg)
    
    # Save PPO results
    with open("ppo_results.json", "w") as f:
        json.dump(ppo_summary, f, indent=4)
        
    # Generate Comparison
    print("\nGenerating performance comparison plots...")
    generate_comparison_plots(baseline_summary, ppo_summary)
    
    # Output comparison table in console
    print("\n=======================================================")
    print("                PERFORMANCE COMPARISON                 ")
    print("=======================================================")
    print(f"{'Metric':<30} | {'Fixed-Time Baseline':<20} | {'Optimized PPO':<15} | {'Improvement':<12}")
    print("-" * 85)
    
    wait_imp = ((baseline_summary['mean_avg_wait'] - ppo_summary['mean_avg_wait']) / baseline_summary['mean_avg_wait']) * 100
    tp_imp = ((ppo_summary['mean_throughput'] - baseline_summary['mean_throughput']) / baseline_summary['mean_throughput']) * 100
    queue_imp = ((baseline_summary['mean_avg_queue'] - ppo_summary['mean_avg_queue']) / baseline_summary['mean_avg_queue']) * 100
    
    print(f"{'Mean Avg Wait Time (s)':<30} | {baseline_summary['mean_avg_wait']:<20.2f} | {ppo_summary['mean_avg_wait']:<15.2f} | {wait_imp:>+10.2f}%")
    print(f"{'Mean System Throughput (veh)':<30} | {baseline_summary['mean_throughput']:<20.1f} | {ppo_summary['mean_throughput']:<15.1f} | {tp_imp:>+10.2f}%")
    print(f"{'Mean Avg Queue Length (veh/lane)':<30} | {baseline_summary['mean_avg_queue']:<20.2f} | {ppo_summary['mean_avg_queue']:<15.2f} | {queue_imp:>+10.2f}%")
    print("=======================================================")

if __name__ == "__main__":
    main()
