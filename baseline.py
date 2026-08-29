import os
import sys
import json
import numpy as np

# Ensure SUMO_HOME is set and tools are imported
if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    sys.exit("Please declare environment variable 'SUMO_HOME'")

import traci

def run_baseline_trial(sumo_cfg, lanes, max_steps=3600):
    # Use sumo.exe command-line binary
    sumo_binary = os.path.join(os.environ['SUMO_HOME'], 'bin', 'sumo.exe')
    sumo_cmd = [sumo_binary, "-c", sumo_cfg]
    
    traci.start(sumo_cmd)
    
    seen_vehicles = set()
    total_waiting_time = 0.0
    total_queue = 0.0
    steps = 0
    
    while steps < max_steps and traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
        steps += 1
        
        active_vehs = traci.vehicle.getIDList()
        seen_vehicles.update(active_vehs)
        
        # Accumulate waiting times and queues second-by-second
        for lane in lanes:
            total_waiting_time += traci.lane.getWaitingTime(lane)
            total_queue += traci.lane.getLastStepHaltingNumber(lane)
            
    active_at_end = len(traci.vehicle.getIDList())
    traci.close()
    
    total_vehs = len(seen_vehicles)
    throughput = total_vehs - active_at_end
    avg_wait = total_waiting_time / total_vehs if total_vehs > 0 else 0.0
    avg_queue = total_queue / (steps * len(lanes)) if steps > 0 else 0.0
    
    return {
        "avg_wait": avg_wait,
        "throughput": throughput,
        "avg_queue": avg_queue,
        "total_vehs": total_vehs
    }

def main():
    sumo_cfg = "mini_traffic.sumocfg"
    lanes = [
        'bottom0A0_0', 'bottom0A0_1',
        'left0A0_0', 'left0A0_1',
        'right0A0_0', 'right0A0_1',
        'top0A0_0', 'top0A0_1'
    ]
    
    num_trials = 10
    results = []
    
    print(f"Running {num_trials} baseline trials under default fixed-time control...")
    for trial in range(1, num_trials + 1):
        print(f"Executing Trial {trial}/{num_trials}...")
        metrics = run_baseline_trial(sumo_cfg, lanes)
        results.append(metrics)
        print(f"  Trial {trial} Results: Avg Wait = {metrics['avg_wait']:.2f}s, Throughput = {metrics['throughput']}, Avg Queue = {metrics['avg_queue']:.2f}")
        
    # Calculate statistics
    avg_waits = [r["avg_wait"] for r in results]
    throughputs = [r["throughput"] for r in results]
    avg_queues = [r["avg_queue"] for r in results]
    
    summary = {
        "trials": results,
        "mean_avg_wait": float(np.mean(avg_waits)),
        "mean_throughput": float(np.mean(throughputs)),
        "mean_avg_queue": float(np.mean(avg_queues))
    }
    
    with open("baseline_results.json", "w") as f:
        json.dump(summary, f, indent=4)
        
    print("\n--- Baseline Summary ---")
    print(f"Mean Average Wait Time per Vehicle: {summary['mean_avg_wait']:.2f} seconds")
    print(f"Mean Throughput: {summary['mean_throughput']:.1f} vehicles")
    print(f"Mean Average Queue Length: {summary['mean_avg_queue']:.2f} vehicles per lane")
    print("Baseline execution completed and results saved to baseline_results.json.")

if __name__ == "__main__":
    main()
